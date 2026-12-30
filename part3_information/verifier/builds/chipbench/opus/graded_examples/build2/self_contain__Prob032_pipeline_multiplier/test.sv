`timescale 1 ps/1 ps

// 4x4 unsigned pipelined multiplier, latency exactly 2 clock cycles.
// Clock period 10; mul_a/mul_b change right after every posedge (new operands
// every cycle); mul_out compared at every negedge and 1 unit before every posedge.  Stimulus: all 256 operand
// pairs back to back, random operands, held operands, asynchronous resets
// asserted between a posedge and the next negedge (mul_out must be 0 at once)
// and short rst_n pulses.  Operands are 0 at the last edge before a reset is
// asserted and while rst_n is low, so designs that only reset mul_out (stage-1
// registers without reset) are accepted; after reset release the first result
// is 0, then the products follow.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [3:0] mul_a, mul_b;
    wire  [7:0] mul_out_ref, mul_out_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if (mul_out_ref !== (mul_out_ref ^ mul_out_dut ^ mul_out_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    end

    task automatic cyc(input logic [3:0] a, input logic [3:0] b);
        @(posedge clk) begin mul_a <= a; mul_b <= b; end
    endtask

    // the operands sampled at the edge before a reset assertion and during the
    // reset are 0 (only mul_out's reset behaviour is checked, not whether the
    // stage-1 registers have a reset)
    task automatic async_reset(input int cycles);
        cyc(0, 0);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) cyc(0, 0);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        cyc(0, 0);
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0;
        repeat (2) @(posedge clk);
        @(negedge clk); #2 rst_n = 1'b1;
        for (int i = 0; i < 256; i++) cyc(i[7:4], i[3:0]);
        for (int i = 255; i >= 0; i--) cyc(i[3:0], i[7:4]);
        repeat (4) cyc(4'hF, 4'hF);
        repeat (3) cyc(4'h0, 4'h0);
        repeat (3) begin cyc(4'hF, 4'hF); cyc(4'h0, 4'hF); cyc(4'hF, 4'h0); end
        // resets in the middle of a stream
        repeat (5) cyc($urandom, $urandom);
        async_reset(2);
        repeat (8) cyc($urandom, $urandom);
        async_reset(0);
        repeat (8) cyc($urandom, $urandom);
        short_pulse();
        repeat (8) cyc($urandom, $urandom);
        repeat (2000) begin
            int r;
            r = $urandom_range(0, 199);
            if (r == 0) async_reset($urandom_range(0, 3));
            else if (r == 1) short_pulse();
            else if (r < 20) repeat ($urandom_range(1, 4)) cyc(mul_a, mul_b);
            else cyc($urandom, $urandom);
        end
        repeat (4) cyc(0, 0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mul_out", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "mul_out");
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
