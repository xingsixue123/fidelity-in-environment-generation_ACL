`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule #(parameter WIDTH=8,DEPTH=16) (
    input wire wclk,
    input wire rclk,
    input wire wrstn,
    input wire rrstn,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata
);

localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp,wp_sent,rp_sent,wp_sync1,wp_sync2,rp_sync1,rp_sync2;
reg [WIDTH-1:0] memory[0:DEPTH-1];
assign wfull=(wp==(rp_sync2 ^ DEPTH));
assign rempty=(rp==wp_sync2);
always @(posedge wclk or negedge wrstn)
 if(!wrstn)begin wp<=0;wp_sent<=0;rp_sync1<=0;rp_sync2<=0;end
 else begin
  if(winc && !wfull)wp<=wp+1'b1;
  wp_sent<=wp;rp_sync1<=rp_sent;rp_sync2<=rp_sync1;
 end
always @(posedge rclk or negedge rrstn)
 if(!rrstn)begin rp<=0;rp_sent<=0;wp_sync1<=0;wp_sync2<=0;end
 else begin
  if(rinc && !rempty)rp<=rp+1'b1;
  rp_sent<=rp;wp_sync1<=wp_sent;wp_sync2<=wp_sync1;
 end
always @(posedge wclk)if(winc && !wfull)memory[wp[AW-1:0]]<=wdata;
always @(posedge rclk)if(rinc && !rempty)rdata<=memory[rp[AW-1:0]];

endmodule
