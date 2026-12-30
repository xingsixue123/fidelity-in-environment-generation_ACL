module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input[$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,
 input rclk,renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];endmodule
module RefModule #(parameter WIDTH=8,DEPTH=16)(input clk,rst_n,winc,rinc,input[WIDTH-1:0]wdata,output wfull,rempty,output[WIDTH-1:0]rdata);
localparam AW=$clog2(DEPTH);reg[AW:0]wptr,rptr;wire write_accept=winc&&!wfull,read_accept=rinc&&!rempty;
assign wfull=(wptr[AW]!=rptr[AW])&&(wptr[AW-1:0]==rptr[AW-1:0]);assign rempty=(wptr==rptr);
always @(posedge clk or negedge rst_n)if(!rst_n)begin wptr<=0;rptr<=0;end else begin if(write_accept)wptr<=wptr+1;if(read_accept)rptr<=rptr+1;end
dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH))ram(.wclk(clk),.wenc(write_accept),.waddr(wptr[AW-1:0]),.wdata,.rclk(clk),.renc(read_accept),.raddr(rptr[AW-1:0]),.rdata);
endmodule
