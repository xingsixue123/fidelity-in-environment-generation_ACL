module RefModule #(parameter WIDTH=8,parameter DEPTH=16)(
  input clk,input rst_n,input winc,input rinc,input [WIDTH-1:0] wdata,output logic wfull,output logic rempty,output logic [WIDTH-1:0] rdata);
  localparam AW=$clog2(DEPTH);
  logic [AW:0] wptr,rptr;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin wptr<=0; rptr<=0; end
    else begin
      if(winc && !wfull) wptr<=wptr+1;
      if(rinc && !rempty) rptr<=rptr+1;
    end
  end
  assign wfull=(wptr[AW]!=rptr[AW]) && (wptr[AW-1:0]==rptr[AW-1:0]);
  assign rempty=(wptr==rptr);
  dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(
    .wclk(clk),.wenc(winc&&!wfull),.waddr(wptr[AW-1:0]),.wdata(wdata),
    .rclk(clk),.renc(rinc&&!rempty),.raddr(rptr[AW-1:0]),.rdata(rdata));
endmodule

module dual_port_RAM #(parameter DEPTH=16,parameter WIDTH=8)(
 input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
  always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
  always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
