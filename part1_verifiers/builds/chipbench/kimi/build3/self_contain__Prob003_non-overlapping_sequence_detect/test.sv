`timescale 1ps/1ps
module tb;
  logic clk=0,rst_n,data;wire match,not_match,rmatch,rnot_match;integer errors=0,samples=0,k;logic[5:0]group;
  always #5 clk=~clk;RefModule refm(clk,rst_n,data,match,not_match);TopModule dut(.clk(clk),.rst_n(rst_n),.data(data),.match(rmatch),.not_match(rnot_match));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({match,not_match}!=={rmatch,rnot_match})errors=errors+1;end
  initial begin rst_n=0;data=0;@(negedge clk);rst_n=1;
    for(k=0;k<200;k=k+1)begin
      case(k%4)0:group=6'b011100;1:group=6'b111111;2:group=6'b000000;default:group=$urandom;endcase
      repeat(6)begin data=group[5];group={group[4:0],1'b0};@(negedge clk);end
      if(k%31==0)begin rst_n=0;#1;rst_n=1;end
    end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
