module RefModule#(parameter WIDTH=8, DEPTH=16)(input wire wclk,
input wire rclk,
input wire wrstn,
input wire rrstn,
input wire winc,
input wire rinc,
input wire [7:0] wdata,
output logic wfull,
output logic rempty,
output logic [7:0] rdata);
localparam PW=$clog2(DEPTH);reg [PW:0] wbin,rbin,wgray,rgray,ws1,ws2,rs1,rs2;function [PW:0] gray(input [PW:0] b);gray=(b>>1)^b;endfunction function [PW:0] bin(input [PW:0] g);integer j;begin bin[PW]=g[PW];for(j=PW-1;j>=0;j=j-1) bin[j]=bin[j+1]^g[j];end endfunction wire [PW:0] rsbin=bin(rs2),wsbin=bin(ws2);assign wfull=(wbin[PW]!=rsbin[PW] && wbin[PW-1:0]==rsbin[PW-1:0]);assign rempty=(rbin==wsbin);wire wenc=wrstn&&winc&&!wfull;wire renc=rrstn&&rinc&&!rempty;dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram_(.wclk(wclk),.wenc(wenc),.waddr(wbin[PW-1:0]),.wdata(wdata),.rclk(rclk),.renc(renc),.raddr(rbin[PW-1:0]),.rdata(rdata));always @(posedge wclk or negedge wrstn) if(!wrstn) begin wbin<=0;wgray<=0;rs1<=0;rs2<=0;end else begin if(wenc) wbin<=wbin+1'b1;wgray<=gray(wbin);rs1<=rgray;rs2<=rs1;end always @(posedge rclk or negedge rrstn) if(!rrstn) begin rbin<=0;rgray<=0;ws1<=0;ws2<=0;end else begin if(renc) rbin<=rbin+1'b1;rgray<=gray(rbin);ws1<=wgray;ws2<=ws1;end
endmodule
module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];endmodule
