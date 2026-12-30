// Reference synchronous FIFO (WIDTH=8, DEPTH=16 by default).
//  - write when winc && !wfull, read when rinc && !rempty (same edge allowed)
//  - wfull / rempty are combinational functions of the pointers (they change right
//    after the edge that fills / empties the FIFO)
//  - rdata is registered: it shows the word read at the last accepted read edge and
//    holds otherwise (like the provided dual_port_RAM read port). It is unspecified
//    (X = don't care) before the first read and after a reset until the next read.
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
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
    reg [AW:0]      wptr, rptr;
    wire [AW:0]     cnt = wptr - rptr;

    assign rempty = (cnt == 0);
    assign wfull  = (cnt == DEPTH);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr  <= '0;
            rptr  <= '0;
            rdata <= 'x;
        end else begin
            if (wen) begin
                mem[wptr[AW-1:0]] <= wdata;
                wptr <= wptr + 1'b1;
            end
            if (ren) begin
                rdata <= mem[rptr[AW-1:0]];
                rptr  <= rptr + 1'b1;
            end
        end
    end
endmodule

// Provided dual-port RAM: the evaluation compiles it together with TopModule
// (the prompt tells designers not to define it).
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end

endmodule
