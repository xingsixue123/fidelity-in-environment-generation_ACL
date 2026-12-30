// Dual-port RAM exactly as provided in the prompt (candidates must not define it).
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

// Synchronous FIFO reference: pointers with one extra wrap bit, flags follow the pointers combinationally
// (no extra delay), asynchronous active-low reset (rempty=1, wfull=0 while rst_n is low),
// write ignored while full, read ignored while empty (even with a simultaneous opposite operation).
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
    reg [AW:0] wptr, rptr;

    assign rempty = (wptr == rptr);
    assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);

    wire do_w = winc & ~wfull;
    wire do_r = rinc & ~rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr <= {(AW+1){1'b0}};
            rptr <= {(AW+1){1'b0}};
        end else begin
            if (do_w) wptr <= wptr + 1'b1;
            if (do_r) rptr <= rptr + 1'b1;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram_i (
        .wclk(clk), .wenc(do_w), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(do_r), .raddr(rptr[AW-1:0]), .rdata(rdata));
endmodule
