// Reference model of the asynchronous FIFO (WIDTH=8, DEPTH=16, gray-coded pointers, 2-flop synchronizers).
//  - each domain has a binary pointer (updated at the edge that accepts the transfer) and a registered gray copy of it
//    ("one edge of its own clock"); the gray copy crosses through two flops of the other clock ("two edges of the other clock")
//  - wfull / rempty are combinational comparisons of the local (binary->gray) pointer with the synchronized remote pointer,
//    so they change right after the edge that moves the local pointer
//  - rdata is a registered read port (loaded at the edge that accepts a read; not reset)
//  - wrstn / rrstn are asynchronous active-low resets of their own domain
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
    output reg [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg [WIDTH-1:0] mem [0:DEPTH-1];

    // ---- write domain ----
    reg  [AW:0] wbin;
    reg  [AW:0] wgray_q;      // registered gray copy of wbin (sent to the read domain)
    reg  [AW:0] rg_w1, rg_w2; // read pointer synchronized into the write domain
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    assign wfull = (wgray == {~rg_w2[AW:AW-1], rg_w2[AW-2:0]});
    wire do_w = winc && !wfull;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin    <= {(AW+1){1'b0}};
            wgray_q <= {(AW+1){1'b0}};
            rg_w1   <= {(AW+1){1'b0}};
            rg_w2   <= {(AW+1){1'b0}};
        end else begin
            if (do_w) begin
                mem[wbin[AW-1:0]] <= wdata;
                wbin <= wbin + 1'b1;
            end
            wgray_q <= wgray;
            rg_w1   <= rgray_q;
            rg_w2   <= rg_w1;
        end
    end

    // ---- read domain ----
    reg  [AW:0] rbin;
    reg  [AW:0] rgray_q;
    reg  [AW:0] wg_r1, wg_r2; // write pointer synchronized into the read domain
    wire [AW:0] rgray = rbin ^ (rbin >> 1);
    assign rempty = (rgray == wg_r2);
    wire do_r = rinc && !rempty;

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin    <= {(AW+1){1'b0}};
            rgray_q <= {(AW+1){1'b0}};
            wg_r1   <= {(AW+1){1'b0}};
            wg_r2   <= {(AW+1){1'b0}};
        end else begin
            if (do_r) begin
                rdata <= mem[rbin[AW-1:0]];
                rbin  <= rbin + 1'b1;
            end
            rgray_q <= rgray;
            wg_r1   <= wgray_q;
            wg_r2   <= wg_r1;
        end
    end
endmodule
