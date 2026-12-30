`timescale 1ns/1ps

module RefModule #(parameter WIDTH=8,DEPTH=16)(
 input wclk,rclk,wrstn,rrstn,winc,rinc,input [WIDTH-1:0] wdata,
 output wire wfull,rempty,output reg [WIDTH-1:0] rdata);
 localparam AW=$clog2(DEPTH);
 reg [AW:0] wp,rp,published_w,published_r,w_sync1,w_sync2,r_sync1,r_sync2;
 reg [WIDTH-1:0] memory[0:DEPTH-1];
 assign wfull=(wp==(r_sync2 ^ DEPTH));
 assign rempty=(rp==w_sync2);
 always @(posedge wclk or negedge wrstn)
  if(!wrstn)begin wp<=0;published_w<=0;r_sync1<=0;r_sync2<=0;end
  else begin
   if(winc&&!wfull)wp<=wp+1'b1;
   published_w<=wp;r_sync1<=published_r;r_sync2<=r_sync1;
  end
 always @(posedge rclk or negedge rrstn)
  if(!rrstn)begin rp<=0;published_r<=0;w_sync1<=0;w_sync2<=0;end
  else begin
   if(rinc&&!rempty)rp<=rp+1'b1;
   published_r<=rp;w_sync1<=published_w;w_sync2<=w_sync1;
  end
 // Match the provided RAM: neither storage nor read-data register resets.
 always @(posedge wclk)if(winc&&!wfull)memory[wp[AW-1:0]]<=wdata;
 always @(posedge rclk)if(rinc&&!rempty)rdata<=memory[rp[AW-1:0]];
endmodule
