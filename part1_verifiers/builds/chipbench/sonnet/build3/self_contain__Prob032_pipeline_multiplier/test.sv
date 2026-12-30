`timescale 1ns/1ps
// Testbench: 4-bit pipelined multiplier, latency exactly two clocks, async active-low reset.
// Inputs change every clock (new operands every cycle => throughput 1/cycle is checked): exhaustive 256 pairs in
// sequential and pseudo-random order, held operands, bursts of zero, then random.
// Resets are applied asynchronously mid-cycle; operands are driven to 0 while reset is applied and over at least
// one clock edge inside the reset (what the pipeline-internal registers hold across a reset is not specified).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] out_ref, out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(out_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (out_ref !== out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b a=%0d b=%0d exp=%0d got=%0d", $time, rst_n, mul_a, mul_b, out_ref, out_dut);
                end
            end
        end
    end

    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    // reset spanning at least one clock edge; operands forced to 0 from the assertion on
    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (ww < 12) ww = 12;
            if (((off + ww) % 10) == 0) ww = ww + 1;
            @(posedge clk);
            #off;
            mul_a = 4'd0; mul_b = 4'd0;
            rst_n = 1'b0;
            #ww;
            rst_n = 1'b1;
        end
    endtask

    integer i, k;
    reg [31:0] lfsr;
    initial begin
        rst_n = 1'b0; mul_a = 0; mul_b = 0;
        lfsr  = 32'h0032_BEEF;
        cyc(3);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        // exhaustive, one pair per clock
        for (i = 0; i < 256; i = i + 1) begin mul_a = i[7:4]; mul_b = i[3:0]; cyc(1); end
        // exhaustive in permuted order (stride 37 over 256)
        for (i = 0; i < 256; i = i + 1) begin mul_a = (i * 37) >> 4; mul_b = (i * 37); cyc(1); end
        // held operands (several cycles each) incl. zero bursts
        for (k = 0; k < 16; k = k + 1) begin mul_a = k[3:0]; mul_b = 4'd15 - k[3:0]; cyc(4); end
        mul_a = 0; mul_b = 0; cyc(5);
        mul_a = 15; mul_b = 15; cyc(5);
        mul_a = 15; mul_b = 0; cyc(1); mul_a = 0; mul_b = 15; cyc(1); mul_a = 1; mul_b = 1; cyc(1); mul_a = 0; mul_b = 0; cyc(4);
        // single isolated multiplications between zero operands (latency visible)
        for (k = 0; k < 20; k = k + 1) begin
            mul_a = 4'd3 + k[3:0]; mul_b = 4'd5 + (k * 7); cyc(1);
            mul_a = 0; mul_b = 0; cyc(4);
        end
        // async resets, mid-cycle, with operands being changed every cycle before
        for (k = 0; k < 20; k = k + 1) begin
            for (i = 0; i < 2 + (k % 4); i = i + 1) begin
                mul_a = 4'd9 + k[3:0] + i[3:0]; mul_b = 4'd11 + (k * 5) + i[3:0]; cyc(1);
            end
            rst_pulse(1 + (k % 8), 12 + k);
            cyc(1);
            for (i = 0; i < 3; i = i + 1) begin mul_a = 4'd13 - i[3:0]; mul_b = 4'd7 + k[3:0]; cyc(1); end
        end
        // random
        for (i = 0; i < 5000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            mul_a = lfsr[3:0];
            mul_b = lfsr[11:8];
            if (lfsr[22:16] == 0) begin
                rst_pulse(1 + (lfsr[25:23] % 8), 12 + (lfsr[29:26] % 9));
                cyc(1);
            end else cyc(1);
        end
        mul_a = 0; mul_b = 0; cyc(6);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
