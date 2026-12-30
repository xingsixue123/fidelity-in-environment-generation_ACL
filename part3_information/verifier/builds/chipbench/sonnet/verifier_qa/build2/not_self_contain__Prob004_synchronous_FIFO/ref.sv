// Provided dual-port RAM (verbatim from the task statement). The candidate must NOT define it.
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr  
,input [WIDTH-1:0] wdata      
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr 
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end 

always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end 

endmodule  

// Synchronous FIFO reference: one clock, async active-low reset, flags combinational from the pointers.
//  write accepted iff winc && !wfull ; read accepted iff rinc && !rempty (a write at full / a read at
//  empty is ignored even when the opposite operation happens in the same cycle).
//  rdata is the registered RAM output: it changes only at an accepted-read edge, a reset does not clear it.
module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
  input              clk,
  input              rst_n,
  input              winc,
  input              rinc,
  input  [WIDTH-1:0] wdata,
  output             wfull,
  output             rempty,
  output [WIDTH-1:0] rdata
);
  localparam AW = $clog2(DEPTH);

  reg [AW:0] wptr, rptr;

  assign rempty = (wptr == rptr);
  assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);

  wire wen = winc & ~wfull;
  wire ren = rinc & ~rempty;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wptr <= 0;
      rptr <= 0;
    end else begin
      if (wen) wptr <= wptr + 1'b1;
      if (ren) rptr <= rptr + 1'b1;
    end
  end

  dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
    .wclk(clk), .wenc(wen), .waddr(wptr[AW-1:0]), .wdata(wdata),
    .rclk(clk), .renc(ren), .raddr(rptr[AW-1:0]),  .rdata(rdata)
  );
endmodule
