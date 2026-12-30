`timescale 1ps/1ps
module tb;

`ifndef TB_COMPARE_SVH
`define TB_COMPARE_SVH
integer tb_errors = 0;
integer tb_samples = 0;
task automatic check64(input [63:0] ref_value, input [63:0] dut_value);
    begin
        tb_samples = tb_samples + 1;
        if (^ref_value === 1'bx) begin end
        else if (ref_value !== dut_value) begin
            if (tb_errors < 5) $display("Mismatch at %0t: ref=%h dut=%h", $time, ref_value, dut_value);
            tb_errors = tb_errors + 1;
        end
    end
endtask
`define CHECK(signal) check64({{(64-$bits(signal)){1'b0}}, signal``_ref}, {{(64-$bits(signal)){1'b0}}, signal``_dut});
`endif
reg clk = 0;
always #5 clk = ~clk;
initial begin
    repeat (5000) @(posedge clk);
    $finish;
end
reg rst,signed_div_i,start_i,annul_i;reg[31:0]opdata1_i,opdata2_i;wire[63:0]result_o_ref,result_o_dut;wire ready_o_ref,ready_o_dut;
RefModule r(.*,.result_o(result_o_ref),.ready_o(ready_o_ref));TopModule d(.*,.result_o(result_o_dut),.ready_o(ready_o_dut));
task check;begin `CHECK(result_o)`CHECK(ready_o)end endtask
task run_div(input[31:0]a,b,input s,input cancel,input drop);integer k;begin
 @(negedge clk);opdata1_i=a;opdata2_i=b;signed_div_i=s;start_i=1;annul_i=0;@(posedge clk);#1;check;
 for(k=1;k<=34;k=k+1)begin @(negedge clk);if(cancel&&k==9)annul_i=1;else annul_i=0;if(drop&&k==33)start_i=0;
  if(k>3&&!cancel)begin opdata1_i=$urandom;opdata2_i=$urandom;signed_div_i=$urandom;end
  @(posedge clk);#1;check;if(cancel&&k==9)begin @(negedge clk);annul_i=0;start_i=0;@(posedge clk);#1;check;k=35;end end
 @(negedge clk);start_i=0;annul_i=0;@(posedge clk);#1;check;end endtask
integer i;reg[31:0]a,b;reg signed[31:0]sa,sb;reg[63:0]expected;initial begin rst=1;signed_div_i=0;opdata1_i=0;opdata2_i=1;start_i=0;annul_i=0;repeat(2)@(posedge clk);#1 rst=0;check;
run_div(100,7,0,0,0);run_div(-100,7,1,0,0);run_div(100,-7,1,0,0);run_div(-100,-7,1,0,0);run_div(32'h80000000,32'hffffffff,1,0,0);run_div(55,0,0,0,0);run_div(1234,17,0,1,0);run_div(98765,31,0,0,1);
for(i=0;i<20;i=i+1)begin a=$urandom;b=$urandom|1;run_div(a,b,$urandom,0,0);end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
