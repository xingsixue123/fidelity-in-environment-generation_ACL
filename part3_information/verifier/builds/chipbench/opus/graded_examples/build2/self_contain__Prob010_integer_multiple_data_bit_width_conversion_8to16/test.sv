`timescale 1 ps/1 ps

// 8 -> 16 bit width converter (pairs of bytes, first byte in the high half; output registered
// at the edge sampling the 2nd byte of a pair, valid_out high one cycle,
// data_out holds in between). Clock period 10; inputs change right after posedges;
// valid_out/data_out compared at every negedge, 1 time unit before every posedge, and right after asynchronous reset
// assertions (reset is asynchronous: mid-cycle assertions and edge-free pulses
// with a pending first byte; the first byte after reset starts a new pair).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst_n, valid_in;
    logic [7:0]  data_in;
    wire         valid_out_ref, valid_out_dut;
    wire [15:0]  data_out_ref, data_out_dut;

    int errors = 0, errortime = 0, samples = 0;
    int e_v = 0, et_v = 0, e_d = 0, et_d = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_dut), .data_out(data_out_dut));

    wire [16:0] r_all = {valid_out_ref, data_out_ref};
    wire [16:0] d_all = {valid_out_dut, data_out_dut};

    task automatic sample();
        samples++;
        if (r_all !== (r_all ^ d_all ^ r_all)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) begin if (e_v == 0) et_v = $time; e_v++; end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin if (e_d == 0) et_d = $time; e_d++; end
    endtask

    // compare mid-cycle (negedge) and 1 time unit before every posedge
    always @(negedge clk) begin sample(); #4 sample(); end

    task automatic cyc(input logic v, input [7:0] d);
        valid_in <= v; data_in <= d;
        @(posedge clk);
    endtask

    task automatic inputs(input int n, input int maxgap);
        for (int i = 0; i < n; i++) begin
            repeat ($urandom_range(0, maxgap)) cyc(0, $urandom);
            cyc(1, $urandom);
        end
    endtask

    task automatic long_reset(input int cycles);
        #2 rst_n = 0;
        #1 sample();
        valid_in <= $urandom; data_in <= $urandom;     // ignored while in reset
        repeat (cycles) @(posedge clk);
        if ($urandom_range(0, 1)) rst_n <= 1;
        else begin @(negedge clk); #2 rst_n = 1; #1 sample(); @(posedge clk); end
    endtask

    task automatic pulse_reset();
        @(negedge clk); #1 rst_n = 0; #1 sample(); #1 rst_n = 1;
        @(posedge clk);
    endtask

    initial begin
        rst_n = 0; valid_in = 0; data_in = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // recognisable bytes at full rate: AB CD -> ABCD, ...
        cyc(1, 8'hAB); cyc(1, 8'hCD); cyc(1, 8'hEF); cyc(1, 8'h01);
        cyc(1, 8'h12); cyc(1, 8'h34); cyc(0, 8'h77); cyc(0, 8'h88);
        // single byte then idle: no output until the second byte arrives
        cyc(1, 8'hF0); cyc(0, 8'h00); cyc(0, 8'hFF); cyc(0, 8'h11); cyc(1, 8'h0F);
        cyc(0, 8'h22); cyc(0, 8'h33); cyc(1, 8'hA5); cyc(0, 8'h44); cyc(1, 8'h5A); cyc(1, 8'hFF); cyc(1, 8'h00);
        // gaps everywhere
        inputs(30, 2);
        // full rate
        inputs(30, 0);
        // resets with a pending first byte / right after a pair
        inputs(1, 0); long_reset(2); inputs(4, 0);
        inputs(1, 0); long_reset(1); inputs(5, 1);
        inputs(1, 0); pulse_reset(); inputs(4, 0);
        inputs(3, 0); pulse_reset(); inputs(4, 0);
        inputs(2, 0); pulse_reset(); inputs(4, 0);          // pulse while valid_out is high
        // random traffic
        for (int n = 0; n < 300; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 40) inputs($urandom_range(1, 7), 0);
            else if (r < 80) inputs($urandom_range(1, 7), $urandom_range(1, 4));
            else if (r < 90) repeat ($urandom_range(1, 6)) cyc(0, $urandom);
            else if (r < 95) pulse_reset();
            else long_reset($urandom_range(1, 3));
        end
        repeat (4) cyc(0, 0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (e_v) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", e_v, et_v);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
        if (e_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", e_d, et_d);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
