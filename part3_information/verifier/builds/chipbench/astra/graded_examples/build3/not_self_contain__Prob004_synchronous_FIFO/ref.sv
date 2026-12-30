`timescale 1ns/1ps

module RefModule #(parameter WIDTH=8,DEPTH=16)(
 input clk,rst_n,winc,rinc,input [WIDTH-1:0] wdata,
 output wire wfull,rempty,output reg [WIDTH-1:0] rdata);
 integer wp,rp,count;
 reg [WIDTH-1:0] memory[0:DEPTH-1];
 wire do_write=winc&&!wfull,do_read=rinc&&!rempty;
 assign wfull=(count==DEPTH);assign rempty=(count==0);
 always @(posedge clk or negedge rst_n)
  if(!rst_n)begin wp<=0;rp<=0;count<=0;end
  else begin
   case({do_write,do_read})2'b10:count<=count+1;2'b01:count<=count-1;endcase
   if(do_write)wp<=(wp==DEPTH-1)?0:wp+1;
   if(do_read)rp<=(rp==DEPTH-1)?0:rp+1;
  end
 always @(posedge clk)begin
  if(do_write)memory[wp]<=wdata;
  if(do_read)rdata<=memory[rp];
 end
endmodule
