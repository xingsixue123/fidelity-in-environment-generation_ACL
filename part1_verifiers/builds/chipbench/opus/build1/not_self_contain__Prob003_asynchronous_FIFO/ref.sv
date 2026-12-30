// Reference: asynchronous FIFO, WIDTH x DEPTH (the testbench instantiates WIDTH=8, DEPTH=16).
//  * write domain: wbin advances at a wclk edge with winc & !wfull; wptr_g <= gray(wbin) every
//    wclk edge (so the Gray pointer seen by the other domain lags wbin by one wclk edge);
//    rq1/rq2: two-flop synchroniser of the read Gray pointer.
//    wfull = gray(wbin) == {~rq2[AW:AW-1], rq2[AW-2:0]}  -> high right after the filling edge.
//  * read domain mirrors it: rempty = gray(rbin) == wq2 -> high right after the emptying edge;
//    a pointer change becomes visible one own-clock edge + two other-clock edges later.
//  * rdata = registered RAM output; specified only right after an accepted read (else X).
//  * wrstn / rrstn: asynchronous active-low resets of the two domains.
module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
    input                  wclk,
    input                  rclk,
    input                  wrstn,
    input                  rrstn,
    input                  winc,
    input                  rinc,
    input      [WIDTH-1:0] wdata,
    output                 wfull,
    output                 rempty,
    output     [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW:0] wbin, rbin, wptr_g, rptr_g, wq1, wq2, rq1, rq2;
    reg [WIDTH-1:0] rdata_r;
    reg             rvalid;
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);
    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);
    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wptr_g <= 0; rq1 <= 0; rq2 <= 0;
        end else begin
            if (wen) begin mem[wbin[AW-1:0]] <= wdata; wbin <= wbin + 1'b1; end
            wptr_g <= wgray;
            rq1 <= rptr_g; rq2 <= rq1;
        end
    end
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rptr_g <= 0; wq1 <= 0; wq2 <= 0; rvalid <= 1'b0;
        end else begin
            if (ren) begin rdata_r <= mem[rbin[AW-1:0]]; rbin <= rbin + 1'b1; end
            rvalid <= ren;
            rptr_g <= rgray;
            wq1 <= wptr_g; wq2 <= wq1;
        end
    end
    assign rdata = rvalid ? rdata_r : {WIDTH{1'bx}};
endmodule
