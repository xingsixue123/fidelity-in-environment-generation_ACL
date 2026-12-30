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
reg rst_n,vld_in;reg[7:0]A,B;wire[15:0]lcm_out_ref,lcm_out_dut;wire[7:0]mcd_out_ref,mcd_out_dut;wire vld_out_ref,vld_out_dut;
RefModule r(.*,.lcm_out(lcm_out_ref),.mcd_out(mcd_out_ref),.vld_out(vld_out_ref));TopModule d(.*,.lcm_out(lcm_out_dut),.mcd_out(mcd_out_dut),.vld_out(vld_out_dut));
task check;begin `CHECK(vld_out)if(vld_out_ref===1'b1)begin `CHECK(lcm_out)`CHECK(mcd_out)end end endtask
task request(input[7:0]aa,bb,input wait_done);integer guard;begin @(negedge clk);A=aa;B=bb;vld_in=1;@(posedge clk);#1;check;@(negedge clk);vld_in=0;if(wait_done)begin guard=0;while(vld_out_ref!==1&&guard<600)begin @(posedge clk);#1;check;guard=guard+1;@(negedge clk);end end end endtask
integer i;initial begin rst_n=0;A=0;B=0;vld_in=0;#1;check;repeat(2)@(posedge clk);#1 rst_n=1;
request(12,18,1);request(7,5,1);request(255,255,1);request(1,1,1);request(48,180,1);request(255,1,0);
for(i=0;i<600;i=i+1)begin A=$urandom;B=(i==0)?0:$urandom;vld_in=1;@(posedge clk);#1;check;@(negedge clk);end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
