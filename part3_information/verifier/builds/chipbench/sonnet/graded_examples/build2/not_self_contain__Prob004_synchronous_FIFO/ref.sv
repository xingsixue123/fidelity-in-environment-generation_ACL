// Reference model for the synchronous FIFO.
//  * Flags are functions of the pointers only (right after the clk edge that changes the level).
//  * A write is accepted iff winc && !wfull, a read iff rinc && !rempty (both evaluated on pre-edge flags).
//  * rdata is the registered read port of the RAM: it only changes on an accepted read (holds otherwise).
//  * Asynchronous active-low reset: empties the FIFO (wfull=0, rempty=1).

// Evaluation-supplied RAM (exact copy of the prompt module; candidates must not define it)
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

// private copy used by RefModule
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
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

    reg [AW:0] wptr, rptr;               // one extra wrap bit
    wire [AW:0] level = wptr - rptr;     // number of stored entries (0..DEPTH)

    assign rempty = (level == 0);
    assign wfull  = (level == DEPTH);

    wire wenc = winc & ~wfull;
    wire renc = rinc & ~rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) wptr <= 0;
        else if (wenc) wptr <= wptr + 1'b1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) rptr <= 0;
        else if (renc) rptr <= rptr + 1'b1;
    end

    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk), .wenc(wenc), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(renc), .raddr(rptr[AW-1:0]), .rdata(rdata)
    );
endmodule
