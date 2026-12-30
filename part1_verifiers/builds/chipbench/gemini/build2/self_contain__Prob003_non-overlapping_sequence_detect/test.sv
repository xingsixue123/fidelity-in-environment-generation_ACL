`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data;
    wire  match_ref, not_match_ref;
    wire  match_dut, not_match_dut;

    RefModule good1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .data      (data),
        .match     (match_ref),
        .not_match (not_match_ref)
    );

    TopModule top_module1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .data      (data),
        .match     (match_dut),
        .not_match (not_match_dut)
    );

    wire [1:0] ref_vec = {match_ref, not_match_ref};
    wire [1:0] dut_vec = {match_dut, not_match_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    task automatic send_group6(input [5:0] grp);
        int k;
        begin
            for (k = 5; k >= 0; k = k - 1) begin
                @(posedge clk);
                data <= grp[k];
            end
        end
    endtask

    integer b, g, seed;

    initial begin
        seed = 32'h0303_CCCC;
        rst_n = 1'b0; data = 1'b0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Exact match 011100, twice back-to-back
        send_group6(6'b011100);
        send_group6(6'b011100);

        // Diverge at every bit position (0..5)
        for (b = 0; b < 6; b = b + 1) begin
            send_group6(6'b011100 ^ (6'd1 << b));
        end

        // Sequence 011100 straddling group boundary (must be two not_match pulses!)
        send_group6(6'b110111);
        send_group6(6'b001111);

        // All-0 and all-1 groups, followed by match
        send_group6(6'b000000);
        send_group6(6'b111111);
        send_group6(6'b011100);

        // Async reset right while match==1 (at negedge after 6th bit sampled)
        @(posedge clk); data <= 1'b0; // 6th bit of previous send_group6 sampled here -> match=1!
        @(negedge clk);
        rst_n <= 1'b0; // match must go 0 asynchronously
        @(posedge clk);
        rst_n <= 1'b1;

        // Async reset pulse strictly between posedges mid-group (after 3 bits -> state is S_M3/S_F3, out of phase with S_IDLE!)
        @(posedge clk); data <= 1'b0;
        @(posedge clk); data <= 1'b1;
        @(posedge clk); data <= 1'b1;
        #2; rst_n = 1'b0;
        @(negedge clk); #2; rst_n = 1'b1; // released before next posedge!
        send_group6(6'b011100); // async reset restarts cleanly at S_IDLE -> matches on 6th bit; sync reset stays out of phase!

        // Async reset while not_match==1
        send_group6(6'b101010);
        @(posedge clk); data <= 1'b0; // 6th bit sampled -> not_match=1!
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Random 6-bit groups (mix of matches and random non-matches)
        for (g = 0; g < 60; g = g + 1) begin
            if (($unsigned($random(seed)) % 4) == 0)
                send_group6(6'b011100);
            else
                send_group6($random(seed));
        end

        repeat (2) @(posedge clk);
        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
