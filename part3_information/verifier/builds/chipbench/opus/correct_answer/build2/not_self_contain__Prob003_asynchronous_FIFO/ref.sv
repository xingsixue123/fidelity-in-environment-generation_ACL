// Reference asynchronous FIFO.
// Binary pointers advance on accepted accesses; their Gray codes are registered one own-clock edge later and
// pass through a 2-flop synchronizer in the other domain ("one edge of its own clock plus two edges of the
// other clock"). wfull / rempty are combinational from the local binary pointer and the synchronized pointer,
// so they assert right after the edge that fills / empties the FIFO.
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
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

    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [WIDTH-1:0] rdata_r;
    reg [AW:0] wbin, rbin;
    reg [AW:0] wgray_q, rgray_q;          // registered Gray pointers
    reg [AW:0] rq1, rq2;                   // read pointer synchronized into wclk domain
    reg [AW:0] wq1, wq2;                   // write pointer synchronized into rclk domain

    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);
    assign rdata  = rdata_r;

    wire wen = winc && !wfull;
    wire ren = rinc && !rempty;

    always @(posedge wclk) if (wen) mem[wbin[AW-1:0]] <= wdata;
    always @(posedge rclk) if (ren) rdata_r <= mem[rbin[AW-1:0]];

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_q <= 0; rq1 <= 0; rq2 <= 0;
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray_q <= wgray;
            rq1 <= rgray_q;
            rq2 <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_q <= 0; wq1 <= 0; wq2 <= 0;
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray_q <= rgray;
            wq1 <= wgray_q;
            wq2 <= wq1;
        end
    end
endmodule
