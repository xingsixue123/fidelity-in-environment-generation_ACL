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

// Asynchronous FIFO reference (two independent clock domains, async active-low resets).
//  * the binary pointer (with one extra wrap bit) moves at the edge that accepts a transfer;
//  * its Gray-coded copy is REGISTERED at the next edge of the same clock;
//  * that registered Gray pointer passes two flip-flops in the other clock domain;
//  * rempty / wfull are computed directly (combinationally) from the own binary pointer
//    and the synchronised Gray pointer of the other domain.
module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
  input              wclk,
  input              rclk,
  input              wrstn,
  input              rrstn,
  input              winc,
  input              rinc,
  input  [WIDTH-1:0] wdata,
  output             wfull,
  output             rempty,
  output [WIDTH-1:0] rdata
);
  localparam AW = $clog2(DEPTH);

  reg [AW:0] wbin, rbin;         // binary pointers (extra wrap bit)
  reg [AW:0] wgray_q, rgray_q;   // registered Gray copies (one own-clock edge after the pointer moved)
  reg [AW:0] wq1_r, wq2_r;       // read  Gray pointer synchronised into the write domain
  reg [AW:0] rq1_w, rq2_w;       // write Gray pointer synchronised into the read domain

  wire [AW:0] wgray_c = wbin ^ (wbin >> 1);
  wire [AW:0] rgray_c = rbin ^ (rbin >> 1);

  assign wfull  = (wgray_c == {~wq2_r[AW:AW-1], wq2_r[AW-2:0]});
  assign rempty = (rgray_c == rq2_w);

  wire wen = winc & ~wfull;
  wire ren = rinc & ~rempty;

  always @(posedge wclk or negedge wrstn) begin
    if (!wrstn) begin
      wbin    <= 0;
      wgray_q <= 0;
      wq1_r   <= 0;
      wq2_r   <= 0;
    end else begin
      if (wen) wbin <= wbin + 1'b1;
      wgray_q <= wgray_c;
      wq1_r   <= rgray_q;
      wq2_r   <= wq1_r;
    end
  end

  always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) begin
      rbin    <= 0;
      rgray_q <= 0;
      rq1_w   <= 0;
      rq2_w   <= 0;
    end else begin
      if (ren) rbin <= rbin + 1'b1;
      rgray_q <= rgray_c;
      rq1_w   <= wgray_q;
      rq2_w   <= rq1_w;
    end
  end

  dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
    .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
    .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]),  .rdata(rdata)
  );
endmodule
