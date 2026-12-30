`timescale 1ps/1ps
module tb;
logic clk=0,rst_n=0,winc=0,rinc=0; logic [7:0] wdata=0;
logic ref_wfull,ref_rempty,dut_wfull,dut_rempty; logic [7:0] ref_rdata,dut_rdata;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 clk=~clk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_wfull,ref_rempty,ref_rdata}) && {ref_wfull,ref_rempty,ref_rdata} !== {dut_wfull,dut_rempty,dut_rdata}) begin if(!errors) $display("First mismatch winc=%b rinc=%b data=%h",winc,rinc,wdata); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 @(posedge clk); rst_n<=1;
 repeat(20) @(posedge clk) begin winc<=!ref_wfull; rinc<=0; wdata<=wdata+1; end
 repeat(8) @(posedge clk) begin winc<=!ref_wfull; rinc<=0; wdata<=wdata+1; end
 repeat(25) @(posedge clk) begin winc<=0; rinc<=!ref_rempty; end
 repeat(3000) @(posedge clk) begin winc<=$urandom; rinc<=$urandom; if(winc) wdata<=wdata+1; end
 #3 finish_flag=1;
end
RefModule ref_i(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(ref_wfull),.rempty(ref_rempty),.rdata(ref_rdata));
TopModule dut_i(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(dut_wfull),.rempty(dut_rempty),.rdata(dut_rdata));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
