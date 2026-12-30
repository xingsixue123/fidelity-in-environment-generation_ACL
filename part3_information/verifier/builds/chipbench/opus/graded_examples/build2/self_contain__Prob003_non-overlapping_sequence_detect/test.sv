`timescale 1 ps/1 ps

// Non-overlapping 011100 detector: input processed in consecutive 6-bit groups
// starting with the first bit sampled after reset; after the edge that samples a
// group's 6th bit, exactly one of match / not_match is high for one cycle (Moore).
// Clock period 10; data changes right after posedges (each bit sampled by exactly one edge,
// groups aligned to reset release); outputs compared at every
// negedge, 1 time unit before every posedge and 1 time unit after each asynchronous
// reset assertion/release.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data;
    wire  match_ref, match_dut, not_match_ref, not_match_dut;

    int errors = 0, errortime = 0, samples = 0;
    int err_m = 0, errt_m = 0, err_n = 0, errt_n = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    task automatic sample();
        samples++;
        if ({match_ref, not_match_ref} !== ({match_ref, not_match_ref} ^ {match_dut, not_match_dut} ^ {match_ref, not_match_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (err_m == 0) errt_m = $time;
            err_m++;
        end
        if (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref)) begin
            if (err_n == 0) errt_n = $time;
            err_n++;
        end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    localparam [5:0] PAT = 6'b011100;

    // drive one bit right after a posedge (or mid-cycle after an async reset event);
    // it is sampled by the next posedge, and the task returns right after that edge
    task automatic bitin(input logic v);
        data <= v;
        @(posedge clk);
    endtask

    task automatic group_in(input [5:0] g);   // MSB (first bit) first
        for (int i = 5; i >= 0; i--) bitin(g[i]);
    endtask

    task automatic bits_in(input [5:0] g, input int n);   // first n bits of g (from MSB)
        for (int i = 5; i > 5 - n; i--) bitin(g[i]);
    endtask

    // asynchronous reset asserted mid-cycle, held for some clock edges
    task automatic long_reset(input int cycles);
        #2 rst_n = 0;
        #1 sample();
        repeat (cycles) @(posedge clk);
        data <= $urandom;
        if ($urandom_range(0, 1)) begin
            @(negedge clk); #2 rst_n = 1; #1 sample();
        end else begin
            @(posedge clk); rst_n <= 1;
        end
    endtask

    // short asynchronous pulse, no clock edge inside
    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #1 sample(); #1 rst_n = 1;
    endtask

    initial begin
        rst_n = 0; data = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;   // released right after this edge; the next edge samples the 1st bit
        // matching groups back to back
        group_in(PAT); group_in(PAT); group_in(PAT);
        // non-matching groups, one for every diverging bit position
        for (int k = 0; k < 6; k++) group_in(PAT ^ (6'b1 << k));
        group_in(PAT);
        group_in(6'b111111); group_in(6'b000000); group_in(PAT);
        // pattern straddling group boundaries must not be detected
        for (int off = 1; off < 6; off++) begin
            logic [11:0] two;
            two = {6'b111111, 6'b111111};
            two[11 - off -: 6] = PAT;
            group_in(two[11:6]); group_in(two[5:0]);
            group_in(PAT);
        end
        // overlapping-looking stream 011100 11100... (only group aligned ones count)
        group_in(6'b011101); group_in(6'b110001); group_in(PAT);
        // resets in the middle of a group restart the grouping
        bits_in(PAT, 3); long_reset(2); group_in(PAT); group_in(6'b100111);
        bits_in(6'b111000, 2); pulse_reset(); group_in(PAT); group_in(PAT);
        bits_in(PAT, 5); pulse_reset(); bitin(0); group_in(PAT);
        group_in(PAT); pulse_reset(); group_in(PAT);                 // pulse during the output cycle
        bits_in(PAT, 6); long_reset(1); group_in(6'b011000);
        bits_in(PAT, 4); long_reset(3); bits_in(PAT, 2); group_in(PAT);
        // random groups with occasional resets
        for (int n = 0; n < 700; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 35) group_in(PAT);
            else if (r < 55) group_in(PAT ^ (6'b1 << $urandom_range(0, 5)));
            else if (r < 90) group_in($urandom);
            else if (r < 95) begin bits_in($urandom, $urandom_range(1, 5)); pulse_reset(); end
            else begin bits_in($urandom, $urandom_range(0, 5)); long_reset($urandom_range(1, 3)); end
        end
        repeat (8) bitin($urandom);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_m, errt_m);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (err_n) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", err_n, errt_n);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
