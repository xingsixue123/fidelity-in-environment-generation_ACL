// Reference: asynchronous FIFO.
// Binary pointers move on the edge that accepts a write/read; their Gray-coded
// copies are registered on the next edge of the same clock, then pass two
// flip-flops in the other clock domain.  wfull / rempty are computed
// combinationally from the current own-domain pointer and the synchronised
// pointer of the other domain.
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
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

    reg  [AW:0] wbin, rbin;          // binary pointers
    reg  [AW:0] wgray_r, rgray_r;    // registered Gray copies
    reg  [AW:0] wq1, wq2;            // write pointer synchronised into rclk
    reg  [AW:0] rq1, rq2;            // read pointer synchronised into wclk

    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin    <= '0;
            wgray_r <= '0;
            rq1     <= '0;
            rq2     <= '0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray_r <= wgray;
            rq1     <= rgray_r;
            rq2     <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin    <= '0;
            rgray_r <= '0;
            wq1     <= '0;
            wq2     <= '0;
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray_r <= rgray;
            wq1     <= wgray_r;
            wq2     <= wq1;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk (wclk),
        .wenc (wen),
        .waddr(wbin[AW-1:0]),
        .wdata(wdata),
        .rclk (rclk),
        .renc (ren),
        .raddr(rbin[AW-1:0]),
        .rdata(rdata)
    );
endmodule

// The provided dual-port RAM (supplied by the environment; submissions must not define it).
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
