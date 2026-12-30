`timescale 1ns/1ps
module RefModule #(parameter WIDTH=8, DEPTH=16)(input wclk,rclk,wrstn,rrstn,winc,rinc,input [WIDTH-1:0] wdata,output wfull,rempty,output [WIDTH-1:0] rdata);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp,wgray,rgray,rq1,rq2,wq1,wq2;
wire [AW:0] current_wgray=wp^(wp>>1), current_rgray=rp^(rp>>1);
wire [AW:0] full_target={~rq2[AW:AW-1],rq2[AW-2:0]};
assign wfull=current_wgray==full_target;
assign rempty=current_rgray==wq2;
wire write_accept=winc&&!wfull;
wire read_accept=rinc&&!rempty;
always @(posedge wclk or negedge wrstn)
 if(!wrstn) begin wp<=0; wgray<=0; rq1<=0; rq2<=0; end
 else begin
  if(write_accept) wp<=wp+1'b1;
  wgray<=current_wgray; rq1<=rgray; rq2<=rq1;
 end
always @(posedge rclk or negedge rrstn)
 if(!rrstn) begin rp<=0; rgray<=0; wq1<=0; wq2<=0; end
 else begin
  if(read_accept) rp<=rp+1'b1;
  rgray<=current_rgray; wq1<=wgray; wq2<=wq1;
 end
dual_port_RAM #(.WIDTH(WIDTH),.DEPTH(DEPTH)) storage(
 .wclk(wclk),.wenc(write_accept),.waddr(wp[AW-1:0]),.wdata(wdata),
 .rclk(rclk),.renc(read_accept),.raddr(rp[AW-1:0]),.rdata(rdata));
endmodule
