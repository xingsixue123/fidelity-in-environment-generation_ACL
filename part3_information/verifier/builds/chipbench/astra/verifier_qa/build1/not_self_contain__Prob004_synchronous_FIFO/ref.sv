// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
    input wire clk,
    input wire rst_n,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output logic wfull,
    output logic rempty,
    output logic [WIDTH-1:0] rdata);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp;
assign wfull=wp[AW]!=rp[AW] && wp[AW-1:0]==rp[AW-1:0];
assign rempty=wp==rp;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin wp<=0; rp<=0; end
 else begin
   if(winc && !wfull) wp<=wp+1'b1;
   if(rinc && !rempty) rp<=rp+1'b1;
 end
dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(
 .wclk(clk),.wenc(winc && !wfull),.waddr(wp[AW-1:0]),.wdata(wdata),
 .rclk(clk),.renc(rinc && !rempty),.raddr(rp[AW-1:0]),.rdata(rdata));
endmodule

// Provided shared RAM: candidates must not redeclare this module.
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
 input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
