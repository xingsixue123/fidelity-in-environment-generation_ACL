`timescale 1ns/1ps
module tb;
reg rst_n,data;
wire match_ref,match_dut;
wire not_match_ref,not_match_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.data(data),.clk(clk),.match(match_ref),.not_match(not_match_ref));
TopModule dut(.rst_n(rst_n),.data(data),.clk(clk),.match(match_dut),.not_match(not_match_dut));
task sample;begin #1;samples=samples+1;if({match_ref,not_match_ref} !== {match_dut,not_match_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0;data=0;#2 sample;repeat(2) tick;@(negedge clk);rst_n=1;#1 sample;
  for(i=0;i<120;i=i+1) begin
    data=(i%6==0)?0:(i%6==1)?1:(i%6==2)?1:(i%6==3)?1:(i%6==4)?0:0;
    if(i%12>=6 && i%6==2)data=0;
    tick;@(negedge clk);
  end
  rst_n=0;#1 sample;$finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
