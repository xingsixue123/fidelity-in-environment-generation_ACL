// Reference: asynchronous FIFO on the provided dual-port RAM (WIDTH=8, DEPTH=16 by default).
//  - binary pointers move on the edge that accepts a write/read; the local flag uses the moved pointer
//    immediately (wfull right after the wclk edge that writes the last free entry, rempty right after
//    the rclk edge that reads the last entry);
//  - the Gray-coded copy of each pointer is registered on the NEXT edge of its own clock, then passes
//    two flip-flops clocked by the other clock; the flags compare against that synchronised value;
//  - wrstn / rrstn: asynchronous active-low resets of the write / read domain;
//  - rdata is the registered RAM output (changes only on an accepted read, not cleared by reset).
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
    reg  [AW:0] wgray_q, rgray_q;    // registered Gray copies (one edge later)
    reg  [AW:0] rq1, rq2;            // read pointer synchronised into wclk domain
    reg  [AW:0] wq1, wq2;            // write pointer synchronised into rclk domain
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);

    wire wen = winc && !wfull;
    wire ren = rinc && !rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_q <= 0; rq1 <= 0; rq2 <= 0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray_q <= wgray;
            rq1     <= rgray_q;
            rq2     <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_q <= 0; wq1 <= 0; wq2 <= 0;
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray_q <= rgray;
            wq1     <= wgray_q;
            wq2     <= wq1;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wen), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(rbin[AW-1:0]), .rdata(rdata)
    );
endmodule

// Provided dual-port RAM (supplied by the environment; submissions must not define it)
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
