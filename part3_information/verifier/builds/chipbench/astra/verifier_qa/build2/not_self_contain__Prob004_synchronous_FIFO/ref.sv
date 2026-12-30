`timescale 1ns/1ps
module RefModule #(parameter WIDTH=8, DEPTH=16)(input clk,rst_n,winc,rinc,input [WIDTH-1:0] wdata,output wfull,rempty,output [WIDTH-1:0] rdata);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp;
assign wfull=(wp[AW]!=rp[AW]) && (wp[AW-1:0]==rp[AW-1:0]);
assign rempty=(wp==rp);
wire write_accept=winc&&!wfull;
wire read_accept=rinc&&!rempty;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin wp<=0; rp<=0; end
 else begin if(write_accept) wp<=wp+1'b1; if(read_accept) rp<=rp+1'b1; end
dual_port_RAM #(.WIDTH(WIDTH),.DEPTH(DEPTH)) storage(
 .wclk(clk),.wenc(write_accept),.waddr(wp[AW-1:0]),.wdata(wdata),
 .rclk(clk),.renc(read_accept),.raddr(rp[AW-1:0]),.rdata(rdata));
endmodule
