`timescale 1 ps/1 ps

// "0110" detector on valid data (Moore accept state, non-overlapping, an invalid
// cycle while in the accept state restarts detection, invalid cycles elsewhere are
// ignored). Clock period 10; inputs change right after posedges; match compared at
// every negedge and 1 time unit before every posedge. Mid-run resets are asserted mid-cycle and match is also checked
// 1 time unit after the assertion (prompt: match = 0 while rst_n = 0).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data, data_valid;
    wire  match_ref, match_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    task automatic sample();
        samples++;
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    // one cycle: drive now (right after a posedge), sampled by the next posedge
    task automatic cyc(input logic v, input logic d);
        data_valid <= v; data <= d;
        @(posedge clk);
    endtask

    // valid bits, with up to maxgap invalid cycles (random data) before each bit
    task automatic vbits(input [7:0] b, input int n, input int maxgap);
        for (int i = n - 1; i >= 0; i--) begin
            repeat ($urandom_range(0, maxgap)) cyc(0, $urandom);
            cyc(1, b[i]);
        end
    endtask

    task automatic long_reset(input int cycles);
        #2 rst_n = 0;
        #1 sample();
        data_valid <= $urandom; data <= $urandom;
        repeat (cycles) @(posedge clk);
        rst_n <= 1;
    endtask

    initial begin
        rst_n = 0; data = 0; data_valid = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // plain detection, then idle
        vbits(8'b0110, 4, 0); cyc(0, 0); cyc(0, 1);
        // back-to-back: 0110 0110 (second 0 of ACC cycle starts the next)
        vbits(8'b01100110, 8, 0); cyc(1, 1); cyc(1, 1);
        // non-overlap: 0110110 detected once
        vbits(8'b0110110, 7, 0); cyc(1, 1);
        // accept state with an invalid cycle (restart), then 110 must not complete
        vbits(8'b0110, 4, 0); cyc(0, 0); vbits(8'b110, 3, 0); cyc(1, 1);
        // accept state with invalid cycle carrying data 1
        vbits(8'b0110, 4, 0); cyc(0, 1); vbits(8'b0110, 4, 0); cyc(1, 1);
        // accept state followed by valid 1
        vbits(8'b0110, 4, 0); cyc(1, 1); vbits(8'b110, 3, 0); cyc(1, 1);
        // invalid cycles inside the sequence are ignored (garbage data on them)
        vbits(8'b0110, 4, 3); cyc(1, 1);
        for (int k = 0; k < 6; k++) begin vbits(8'b0110, 4, 2); vbits(8'b1, 1, 0); end
        // prefix variants: 00110, 010110, 0110 after 0111
        vbits(8'b00110, 5, 1); cyc(1, 1); vbits(8'b010110, 6, 1); cyc(1, 1); vbits(8'b01110110, 8, 1); cyc(1, 1);
        // 011 followed by more 1s must restart (no false 0110 on 011110 / 0111110)
        vbits(8'b011110, 6, 0); cyc(1, 1); vbits(8'b0111110, 7, 1); cyc(1, 1); vbits(8'b0101_0110, 8, 0); cyc(1, 1);
        // reset during accept state and during partial sequence
        vbits(8'b0110, 4, 0); long_reset(2);
        vbits(8'b011, 3, 0); long_reset(1); vbits(8'b0, 1, 0); cyc(1, 1);
        vbits(8'b011, 3, 0); long_reset(2); vbits(8'b110, 3, 0); cyc(1, 1);
        // random traffic
        for (int n = 0; n < 900; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 30) vbits(8'b0110, 4, $urandom_range(0, 2));
            else if (r < 40) vbits(8'b0110_0110, 8, $urandom_range(0, 1));
            else if (r < 43) long_reset($urandom_range(1, 3));
            else if (r < 70) repeat ($urandom_range(1, 6)) cyc($urandom_range(0, 3) != 0, $urandom);
            else repeat ($urandom_range(1, 6)) cyc($urandom, $urandom);
        end
        repeat (4) cyc(1, 1);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
