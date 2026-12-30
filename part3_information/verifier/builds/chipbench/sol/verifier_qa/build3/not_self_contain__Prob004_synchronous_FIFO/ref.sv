module RefModule #(parameter WIDTH=8, DEPTH=16)(input wire clk, input wire rst_n, input wire winc, input wire rinc, input wire [7:0] wdata, output logic wfull, output logic rempty, output logic [7:0] rdata);
localparam P=$clog2(DEPTH); logic [P:0] wp,rp; wire wgo=winc&&!wfull;wire rgo=rinc&&!rempty;assign wfull=(wp[P]!=rp[P])&&(wp[P-1:0]==rp[P-1:0]);assign rempty=wp==rp;always @(posedge clk or negedge rst_n) if(!rst_n) begin wp<=0;rp<=0;end else begin if(wgo)wp<=wp+1'b1;if(rgo)rp<=rp+1'b1;end dual_port_RAM #(.WIDTH(WIDTH),.DEPTH(DEPTH)) mem(.wclk(clk),.wenc(wgo&&rst_n),.waddr(wp[P-1:0]),.wdata(wdata),.rclk(clk),.renc(rgo&&rst_n),.raddr(rp[P-1:0]),.rdata(rdata));
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
