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

    reg  [AW:0] wptr, rptr;               // one extra wrap bit
    wire        full_i  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);
    wire        empty_i = (wptr == rptr);
    wire        wenc    = winc & ~full_i;  // no write while full (even with a read)
    wire        renc    = rinc & ~empty_i; // no read while empty (even with a write)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)    wptr <= '0;
        else if (wenc) wptr <= wptr + 1'b1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)    rptr <= '0;
        else if (renc) rptr <= rptr + 1'b1;
    end

    wire [WIDTH-1:0] ram_rdata;
    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk), .wenc(wenc), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(renc), .raddr(rptr[AW-1:0]), .rdata(ram_rdata)
    );

    // Don't-care windows (reference drives X):
    //  * flags between reset assertion and the next posedge clk (sync/async reset not specified)
    //  * rdata from reset until the first read after it (rdata reset value not specified)
    reg rst_window = 1'b1;
    always @(negedge rst_n) rst_window <= 1'b1;
    always @(posedge clk)   rst_window <= 1'b0;

    reg rdata_unknown = 1'b1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)    rdata_unknown <= 1'b1;
        else if (renc) rdata_unknown <= 1'b0;
    end

    assign wfull  = rst_window ? 1'bx : full_i;
    assign rempty = rst_window ? 1'bx : empty_i;
    assign rdata  = rdata_unknown ? {WIDTH{1'bx}} : ram_rdata;
endmodule
