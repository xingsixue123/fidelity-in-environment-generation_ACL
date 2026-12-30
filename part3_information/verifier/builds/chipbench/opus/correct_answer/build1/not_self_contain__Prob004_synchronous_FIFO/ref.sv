`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: synchronous FIFO.
//  - a write is accepted at a rising edge with winc && !wfull, a read with rinc && !rempty
//    (the testbench never writes when full / reads when empty, since the task leaves that open)
//  - wfull / rempty describe the FIFO contents after the last edge (full: DEPTH entries,
//    empty: 0 entries)
//  - rdata: registered RAM read; the entry read at an edge is visible until the next edge.
//    At other times rdata is not specified -> X (don't care).
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input                  clk,
    input                  rst_n,
    input                  winc,
    input                  rinc,
    input      [WIDTH-1:0] wdata,
    output                 wfull,
    output                 rempty,
    output     [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW:0]      wptr, rptr;       // extra wrap bit
    reg [WIDTH-1:0] rdata_q;
    reg             rvalid;

    assign rempty = (wptr == rptr);
    assign wfull  = (wptr[AW-1:0] == rptr[AW-1:0]) && (wptr[AW] != rptr[AW]);
    assign rdata  = rvalid ? rdata_q : {WIDTH{1'bx}};

    wire do_write = winc && !wfull;
    wire do_read  = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= 0; rptr <= 0; rvalid <= 1'b0;
        end else begin
            if (do_write) begin
                mem[wptr[AW-1:0]] <= wdata;
                wptr <= wptr + 1'b1;
            end
            if (do_read) begin
                rdata_q <= mem[rptr[AW-1:0]];
                rptr <= rptr + 1'b1;
            end
            rvalid <= do_read;
        end
    end
endmodule
