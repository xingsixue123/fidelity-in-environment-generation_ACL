`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: asynchronous FIFO (gray-code pointers, 2-flop synchronisers).
//  - binary write pointer advances on a wclk edge with winc && !wfull; its gray code is
//    registered at the following wclk edge and then passes two rclk flops
//    ("one edge of its own clock plus two edges of the other clock"); same for the read side.
//  - rempty / wfull are combinational compares of the local (just updated) pointer with the
//    synchronised remote pointer: they assert right after the edge that empties / fills.
//  - rdata: the entry read at an rclk edge with rinc && !rempty is visible until the next rclk
//    edge.  At other times rdata is not specified by the task -> X (don't care).
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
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
    reg [AW:0] wbin, rbin;           // binary pointers (one extra wrap bit)
    reg [AW:0] wgray_q, rgray_q;     // registered gray pointers
    reg [AW:0] w2r_1, w2r_2;         // write pointer synchronised into rclk domain
    reg [AW:0] r2w_1, r2w_2;         // read pointer synchronised into wclk domain
    reg [WIDTH-1:0] rdata_q;
    reg             rvalid;

    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~r2w_2[AW:AW-1], r2w_2[AW-2:0]});
    assign rempty = (rgray == w2r_2);
    assign rdata  = rvalid ? rdata_q : {WIDTH{1'bx}};

    wire do_write = winc && !wfull;
    wire do_read  = rinc && !rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_q <= 0; r2w_1 <= 0; r2w_2 <= 0;
        end else begin
            if (do_write) wbin <= wbin + 1'b1;
            wgray_q <= wgray;
            r2w_1   <= rgray_q;
            r2w_2   <= r2w_1;
        end
    end

    always @(posedge wclk) begin
        if (wrstn && do_write) mem[wbin[AW-1:0]] <= wdata;
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_q <= 0; w2r_1 <= 0; w2r_2 <= 0; rvalid <= 1'b0;
        end else begin
            if (do_read) begin
                rbin    <= rbin + 1'b1;
                rdata_q <= mem[rbin[AW-1:0]];
            end
            rvalid  <= do_read;
            rgray_q <= rgray;
            w2r_1   <= wgray_q;
            w2r_2   <= w2r_1;
        end
    end
endmodule
