module RefModule #(parameter WIDTH=8,parameter DEPTH=16)(
  input wclk,input rclk,input wrstn,input rrstn,input winc,input rinc,input [WIDTH-1:0] wdata,
  output logic wfull,output logic rempty,output logic [WIDTH-1:0] rdata);
  localparam AW=$clog2(DEPTH);
  logic [AW:0] wptr,rptr; logic [AW:0] wptr_gray,rptr_gray,wptr_sync1,wptr_sync2,rptr_sync1,rptr_sync2;
  wire [AW:0] wptr_sync_bin;
  function automatic [AW:0] Ref_gray_to_bin(input [AW:0] gray);
    integer i;
    begin
      Ref_gray_to_bin[AW]=gray[AW];
      for(i=AW-1;i>=0;i=i-1) Ref_gray_to_bin[i]=Ref_gray_to_bin[i+1]^gray[i];
    end
  endfunction
  assign wptr_sync_bin=Ref_gray_to_bin(wptr_sync2);
  always @(posedge wclk or negedge wrstn) begin
    if(!wrstn) begin wptr<=0; wptr_gray<=0; end
    else begin
      if(winc && !wfull) wptr<=wptr+1;
      wptr_gray<=(wptr>>1)^wptr;
    end
  end
  always @(posedge rclk or negedge rrstn) begin
    if(!rrstn) begin rptr<=0; rptr_gray<=0; wptr_sync1<=0; wptr_sync2<=0; end
    else begin
      if(rinc && !rempty) rptr<=rptr+1;
      rptr_gray<=(rptr>>1)^rptr;
      wptr_sync1<=wptr_gray;
      wptr_sync2<=wptr_sync1;
    end
  end
  always @(posedge wclk or negedge wrstn) if(!wrstn) begin rptr_sync1<=0; rptr_sync2<=0; end
  else begin rptr_sync1<=rptr_gray; rptr_sync2<=rptr_sync1; end
  assign wfull=(wptr[AW]!=wptr_sync_bin[AW]) && (wptr[AW-1:0]==wptr_sync_bin[AW-1:0]);
  assign rempty=(rptr==wptr_sync_bin);
  dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(
    .wclk(wclk),.wenc(winc&&!wfull),.waddr(wptr[AW-1:0]),.wdata(wdata),
    .rclk(rclk),.renc(rinc&&!rempty),.raddr(rptr[AW-1:0]),.rdata(rdata));
endmodule

module dual_port_RAM #(parameter DEPTH=16,parameter WIDTH=8)(
 input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
  reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
  always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
  always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
