// Reference: synchronous FIFO, WIDTH x DEPTH (the testbench instantiates WIDTH=8, DEPTH=16).
//  * write accepted at an edge with winc & !wfull, read accepted at an edge with rinc & !rempty
//  * wfull / rempty describe the current occupancy (DEPTH / 0 entries), i.e. they change right
//    after the edge that fills / empties the FIFO
//  * rdata is the registered RAM output: right after an accepted read it shows the entry read;
//    in all other cycles rdata is not specified (X = not compared)
//  * reset type is not specified (the testbench does not compare while rst_n is low)
module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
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
    reg [AW:0]      wp, rp;
    reg [WIDTH-1:0] rdata_r;
    reg             rvalid;
    assign rempty = (wp == rp);
    assign wfull  = (wp == {~rp[AW], rp[AW-1:0]});
    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wp <= 0; rp <= 0; rvalid <= 1'b0;
        end else begin
            if (wen) begin mem[wp[AW-1:0]] <= wdata; wp <= wp + 1'b1; end
            if (ren) begin rdata_r <= mem[rp[AW-1:0]]; rp <= rp + 1'b1; end
            rvalid <= ren;
        end
    end
    assign rdata = rvalid ? rdata_r : {WIDTH{1'bx}};
endmodule
