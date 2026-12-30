// Provided dual-port RAM (supplied by the environment; the submission must NOT define it)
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

// Synchronous FIFO.
//  * pointers have one extra wrap bit; wfull / rempty are combinational functions of the pointers, so they
//    change right after the clock edge that fills / empties the FIFO
//  * a write at full is ignored (even with a simultaneous read); a read at empty is ignored (even with a
//    simultaneous write)
//  * rdata is the registered RAM output: it changes only at the edge of an accepted read and is not cleared by reset
//  * asynchronous active-low reset of the pointers (rempty = 1, wfull = 0 while rst_n is low)
module RefModule #(parameter WIDTH = 8,
                   parameter DEPTH = 16)(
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

    reg [AW:0] wptr;
    reg [AW:0] rptr;

    assign rempty = (wptr == rptr);
    assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) wptr <= {(AW+1){1'b0}};
        else if (wen) wptr <= wptr + 1'b1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) rptr <= {(AW+1){1'b0}};
        else if (ren) rptr <= rptr + 1'b1;
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk (clk),
        .wenc (wen),
        .waddr(wptr[AW-1:0]),
        .wdata(wdata),
        .rclk (clk),
        .renc (ren),
        .raddr(rptr[AW-1:0]),
        .rdata(rdata)
    );
endmodule
