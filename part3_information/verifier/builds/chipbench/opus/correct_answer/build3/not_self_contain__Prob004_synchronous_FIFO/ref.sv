// Reference model: synchronous FIFO (WIDTH=8, DEPTH=16 in the testbench).
// wfull/rempty are combinational from the occupancy (they change right after the edge that fills/empties);
// a write is accepted when winc=1 and the FIFO is not full, a read when rinc=1 and it is not empty;
// rdata behaves like the provided dual_port_RAM read port (registered on an accepted read, not reset).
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
    output reg [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW-1:0] wp, rp;
    reg [AW:0]   cnt;
    wire we = winc && !wfull;
    wire re = rinc && !rempty;
    assign wfull  = (cnt == DEPTH);
    assign rempty = (cnt == 0);

    always @(posedge clk) begin
        if (rst_n && we) mem[wp] <= wdata;
        if (rst_n && re) rdata   <= mem[rp];
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wp <= 0; rp <= 0; cnt <= 0;
        end else begin
            if (we) wp <= (wp == DEPTH - 1) ? 0 : wp + 1'b1;
            if (re) rp <= (rp == DEPTH - 1) ? 0 : rp + 1'b1;
            cnt <= cnt + we - re;
        end
    end
endmodule
