// Reference model: synchronous FIFO, WIDTH=8, DEPTH=16, one clock.
//  * pointers have one extra wrap bit; wfull / rempty are pure functions of the pointers
//    (wfull <=> occupancy == DEPTH, rempty <=> occupancy == 0), updated at every clock edge.
//  * write accepted at an edge iff winc && !wfull ; read accepted iff rinc && !rempty (flags seen BEFORE the edge).
//  * rdata is registered (same behaviour as the provided dual_port_RAM): at an accepted read edge it takes the oldest
//    entry; otherwise it holds.
//  * rst_n active low (reference uses an asynchronous clear of the pointers; the memory/rdata are not reset).
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input              clk,
    input              rst_n,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output reg [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg [AW:0] wptr, rptr;
    reg [WIDTH-1:0] mem [0:DEPTH-1];

    assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);
    assign rempty = (wptr == rptr);

    wire wen = winc && !wfull;
    wire ren = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= 0;
            rptr <= 0;
        end else begin
            if (wen) wptr <= wptr + 1'b1;
            if (ren) rptr <= rptr + 1'b1;
        end
    end

    always @(posedge clk) begin
        if (wen) mem[wptr[AW-1:0]] <= wdata;
        if (ren) rdata <= mem[rptr[AW-1:0]];
    end
endmodule
