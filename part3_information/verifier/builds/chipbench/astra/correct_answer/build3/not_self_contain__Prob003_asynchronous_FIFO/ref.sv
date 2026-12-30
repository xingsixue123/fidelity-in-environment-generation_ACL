`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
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
reg [AW:0] wp,rp,wp_publish,rp_publish,wp_sync1,wp_sync2,rp_sync1,rp_sync2;
reg [WIDTH-1:0] memory[0:DEPTH-1];
wire [AW:0] distance=wp-rp_sync2;
always @* begin wfull=(distance==DEPTH); rempty=(rp==wp_sync2); end
always @(posedge wclk) if(winc&&!wfull) memory[wp[AW-1:0]]<=wdata;
always @(posedge rclk) if(rinc&&!rempty) rdata<=memory[rp[AW-1:0]];
always @(posedge wclk or negedge wrstn)
 if(!wrstn) begin wp<=0; wp_publish<=0; rp_sync1<=0; rp_sync2<=0; end
 else begin
  if(winc&&!wfull) wp<=wp+1'b1;
  wp_publish<=wp; rp_sync1<=rp_publish; rp_sync2<=rp_sync1;
 end
always @(posedge rclk or negedge rrstn)
 if(!rrstn) begin rp<=0; rp_publish<=0; wp_sync1<=0; wp_sync2<=0; end
 else begin
  if(rinc&&!rempty) rp<=rp+1'b1;
  rp_publish<=rp; wp_sync1<=wp_publish; wp_sync2<=wp_sync1;
 end

endmodule
