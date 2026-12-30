// Reference model: synchronous FIFO (WIDTH=8, DEPTH=16 defaults) on top of a dual-port RAM with a
// registered read port (rdata changes only at an edge that performs a read).
// A write is accepted when winc=1 and the FIFO is not full, a read when rinc=1 and it is not empty.
//
// The specification does not fix whether wfull/rempty are combinational functions of the pointers
// or registered one cycle later, nor the flag values during/just after reset. The flags are therefore
// driven to 'x (don't care) during reset, in the first cycle after reset, and in a cycle in which the
// full (empty) condition differs from the previous cycle; the testbench never requests a write
// (read) in a cycle where wfull (rempty) is 'x, so both flag styles see the same accepted traffic.
module Ref_sync_fifo_ram #(parameter DEPTH = 16, parameter WIDTH = 8) (
    input                          clk,
    input                          wenc,
    input      [$clog2(DEPTH)-1:0] waddr,
    input      [WIDTH-1:0]         wdata,
    input                          renc,
    input      [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0]         rdata
);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    always @(posedge clk) if (wenc) mem[waddr] <= wdata;
    always @(posedge clk) if (renc) rdata <= mem[raddr];
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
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
    reg  [AW:0] wptr, rptr;
    wire [AW:0] used      = wptr - rptr;
    wire        full_now  = (used == DEPTH);
    wire        empty_now = (used == 0);
    wire        wen = winc & ~full_now;
    wire        ren = rinc & ~empty_now;
    reg         full_prev, empty_prev, prev_valid;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= 0; rptr <= 0; prev_valid <= 1'b0;
        end else begin
            if (wen) wptr <= wptr + 1'b1;
            if (ren) rptr <= rptr + 1'b1;
            full_prev  <= full_now;
            empty_prev <= empty_now;
            prev_valid <= 1'b1;
        end
    end

    assign wfull  = (rst_n && prev_valid && full_prev  == full_now)  ? full_now  : 1'bx;
    assign rempty = (rst_n && prev_valid && empty_prev == empty_now) ? empty_now : 1'bx;

    Ref_sync_fifo_ram #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .clk(clk), .wenc(wen), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .renc(ren), .raddr(rptr[AW-1:0]), .rdata(rdata));
endmodule
