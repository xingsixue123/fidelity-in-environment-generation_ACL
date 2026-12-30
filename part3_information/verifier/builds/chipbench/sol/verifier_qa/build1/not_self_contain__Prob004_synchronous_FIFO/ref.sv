module RefModule#(parameter WIDTH=8, DEPTH=16)(input wire clk,
input wire rst_n,
input wire winc,
input wire rinc,
input wire [7:0] wdata,
output logic wfull,
output logic rempty,
output logic [7:0] rdata);
localparam PW=$clog2(DEPTH);reg [PW:0] wp,rp;assign wfull=(wp[PW]!=rp[PW] && wp[PW-1:0]==rp[PW-1:0]);assign rempty=(wp==rp);wire wenc=rst_n&&winc&&!wfull;wire renc=rst_n&&rinc&&!rempty;dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram_(.wclk(clk),.wenc(wenc),.waddr(wp[PW-1:0]),.wdata(wdata),.rclk(clk),.renc(renc),.raddr(rp[PW-1:0]),.rdata(rdata));always @(posedge clk or negedge rst_n) if(!rst_n) begin wp<=0;rp<=0;end else begin if(wenc) wp<=wp+1'b1;if(renc) rp<=rp+1'b1;end
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];endmodule
