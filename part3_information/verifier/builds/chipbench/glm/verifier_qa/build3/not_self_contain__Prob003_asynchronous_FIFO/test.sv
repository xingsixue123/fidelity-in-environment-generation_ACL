`timescale 1ps/1ps
module tb;
logic wclk=0,rclk=0,wrstn=0,rrstn=0,winc=0,rinc=0; logic [7:0] wdata=0;
logic ref_wfull,ref_rempty,dut_wfull,dut_rempty; logic [7:0] ref_rdata,dut_rdata;
int errors,samples; bit finish_flag=0,strobe=0;
initial forever #5 wclk=~wclk;
initial forever #13 rclk=~rclk;
task wait_for_end_of_timestep; repeat(5) begin strobe<=!strobe; @(strobe); end endtask
task compare; if(!$isunknown({ref_wfull,ref_rempty,ref_rdata}) && {ref_wfull,ref_rempty,ref_rdata} !== {dut_wfull,dut_rempty,dut_rdata}) begin if(!errors) $display("First mismatch winc=%b rinc=%b data=%h",winc,rinc,wdata); errors++; end samples++; endtask
initial begin #1; forever begin wait_for_end_of_timestep; compare; if(finish_flag) $finish; #1; end end
initial begin
 repeat(5) @(posedge wclk); wrstn<=1;
 repeat(5) @(posedge rclk); rrstn<=1;
 fork
  repeat(30) @(posedge wclk) begin winc<=!ref_wfull; wdata<=wdata+1; end
  repeat(10) @(posedge rclk) rinc<=0;
 join
 repeat(10) @(posedge wclk) winc<=!ref_wfull;
 fork
  repeat(40) @(posedge rclk) rinc<=!ref_rempty;
  repeat(20) @(posedge wclk) winc<=0;
 join
 fork
  repeat(3000) @(posedge wclk) begin winc<=($urandom&3)!=0; if(winc) wdata<=wdata+1; end
  repeat(3000) @(posedge rclk) rinc<=($urandom&3)!=0;
 join
 #3 finish_flag=1;
end
RefModule ref_i(.wclk,.rclk,.wrstn,.rrstn,.winc,.rinc,.wdata,.wfull(ref_wfull),.rempty(ref_rempty),.rdata(ref_rdata));
TopModule dut_i(.wclk,.rclk,.wrstn,.rrstn,.winc,.rinc,.wdata,.wfull(dut_wfull),.rempty(dut_rempty),.rdata(dut_rdata));
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
