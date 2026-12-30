// Reference model: synchronous FIFO (default WIDTH=8, DEPTH=16) on a dual-port RAM
// with a registered read port (copy of the provided RAM under a Ref_ name).
//   write: posedge clk, winc && !wfull  -> RAM[wptr] <= wdata, wptr++
//   read : posedge clk, rinc && !rempty -> rdata <= RAM[rptr] (registered), rptr++
//   wfull / rempty are functions of the pointers, i.e. they change right after the clock edge.
//   rst_n active low (modelled asynchronous); empties the FIFO.

module Ref_dual_port_RAM #(parameter DEPTH = 16,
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
    if (wenc)
        RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
    if (renc)
        rdata <= RAM_MEM[raddr];
end

endmodule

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

    // pointers with one wrap bit (DEPTH is a power of two)
    reg [AW:0] wptr, rptr;

    assign rempty = (wptr == rptr);
    assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);

    wire we = winc && !wfull;
    wire re = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= {(AW+1){1'b0}};
            rptr <= {(AW+1){1'b0}};
        end else begin
            if (we) wptr <= wptr + 1'b1;
            if (re) rptr <= rptr + 1'b1;
        end
    end

    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk), .wenc(we), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(re), .raddr(rptr[AW-1:0]), .rdata(rdata)
    );
endmodule
