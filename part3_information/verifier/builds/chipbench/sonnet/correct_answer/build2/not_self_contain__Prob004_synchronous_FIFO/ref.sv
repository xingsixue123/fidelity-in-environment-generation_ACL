// Reference model of the synchronous FIFO (WIDTH=8, DEPTH=16) with its own storage array.
//  - wfull / rempty are combinational functions of the occupancy count (change right after the edge)
//  - a write is accepted when winc && !wfull, a read when rinc && !rempty (both may happen in one cycle)
//  - rdata is a registered read port: it is loaded at the edge that accepts a read with the entry at the read pointer
//    and holds its value otherwise (it is not reset)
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

    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW-1:0]    wp;
    reg [AW-1:0]    rp;
    reg [AW:0]      cnt;

    assign wfull  = (cnt == DEPTH);
    assign rempty = (cnt == 0);

    wire do_w = winc && !wfull;
    wire do_r = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wp  <= {AW{1'b0}};
            rp  <= {AW{1'b0}};
            cnt <= {(AW+1){1'b0}};
        end else begin
            if (do_w) begin
                mem[wp] <= wdata;
                wp      <= (wp == DEPTH - 1) ? {AW{1'b0}} : wp + 1'b1;
            end
            if (do_r) begin
                rdata   <= mem[rp];
                rp      <= (rp == DEPTH - 1) ? {AW{1'b0}} : rp + 1'b1;
            end
            if (do_w && !do_r)      cnt <= cnt + 1'b1;
            else if (!do_w && do_r) cnt <= cnt - 1'b1;
        end
    end
endmodule
