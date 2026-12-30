`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst;
    reg signed_div_i;
    reg [31:0] opdata1_i;
    reg [31:0] opdata2_i;
    reg start_i;
    reg annul_i;
    wire [63:0] result_o;
    wire ready_o;
    wire [63:0] result_o_ref;
    wire [63:0] result_o_dut;
    wire ready_o_ref;
    wire ready_o_dut;

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref));
    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({result_o_ref, ready_o_ref} !== {result_o_dut, ready_o_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst=1;signed_div_i=0;opdata1_i=0;opdata2_i=0;start_i=0;annul_i=0;tick;tick;rst=0;tick;
// Divide by zero has its specified short latency.
opdata1_i=32'hdeadbeef;opdata2_i=0;start_i=1;tick;tick;tick;tick;start_i=0;tick;
// Unsigned, signed, and extreme operands.
for(i=0;i<14;i=i+1)begin
  case(i)
   0:begin signed_div_i=0;opdata1_i=100;opdata2_i=7;end
   1:begin signed_div_i=1;opdata1_i=-100;opdata2_i=7;end
   2:begin signed_div_i=1;opdata1_i=100;opdata2_i=-7;end
   3:begin signed_div_i=1;opdata1_i=-100;opdata2_i=-7;end
   4:begin signed_div_i=1;opdata1_i=32'h80000000;opdata2_i=-1;end
   5:begin signed_div_i=0;opdata1_i=32'hffffffff;opdata2_i=1;end
   6:begin signed_div_i=0;opdata1_i=0;opdata2_i=32'hffffffff;end
   default:begin signed_div_i=$urandom;opdata1_i=$urandom;opdata2_i=$urandom|1;end
  endcase
  start_i=1;tick;repeat(33)tick;tick;tick;start_i=0;tick;
end
// Cancellation and abandonment before the result edge.
signed_div_i=0;opdata1_i=32'hffffffff;opdata2_i=3;start_i=1;tick;repeat(8)tick;annul_i=1;tick;annul_i=0;start_i=0;tick;
start_i=1;tick;repeat(32)tick;start_i=0;tick;tick;
// Result signs are sampled near completion, independently of magnitude signs.
start_i=1;signed_div_i=0;opdata1_i=100;opdata2_i=7;tick;repeat(31)tick;signed_div_i=1;opdata1_i=-100;tick;tick;tick;start_i=0;tick;
        $finish;
    end

    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
