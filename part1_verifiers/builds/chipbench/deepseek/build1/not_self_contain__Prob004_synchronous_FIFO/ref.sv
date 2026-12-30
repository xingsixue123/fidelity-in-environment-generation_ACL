module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
    input  clk,
    input  rst_n,
    input  winc,
    input  rinc,
    input  [WIDTH-1:0] wdata,
    output wfull,
    output rempty,
    output [WIDTH-1:0] rdata
);
    localparam ASIZE = $clog2(DEPTH);
    reg [ASIZE-1:0] wp, rp;
    reg [ASIZE:0] count;
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg wfull_r, rempty_r;
    reg [WIDTH-1:0] rdata_r;
    integer i;
    initial begin
        for (i=0;i<DEPTH;i=i+1) mem[i] = {WIDTH{1'b0}};
    end
    wire do_write = winc && !wfull_r;
    wire do_read  = rinc && !rempty_r;
    wire [ASIZE:0] count_next = count + (do_write ? 1'b1 : 1'b0) - (do_read ? 1'b1 : 1'b0);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wp <= 0;
            rp <= 0;
            count <= 0;
            wfull_r <= 1'b0;
            rempty_r <= 1'b1;
            rdata_r <= {WIDTH{1'b0}};
        end else begin
            if (do_write) begin
                mem[wp] <= wdata;
                wp <= wp + 1'b1;
            end
            if (do_read) begin
                rp <= rp + 1'b1;
                rdata_r <= mem[rp];
            end
            count <= count_next;
            wfull_r <= (count_next == DEPTH);
            rempty_r <= (count_next == 0);
        end
    end
    assign wfull = wfull_r;
    assign rempty = rempty_r;
    assign rdata = rdata_r;
endmodule
