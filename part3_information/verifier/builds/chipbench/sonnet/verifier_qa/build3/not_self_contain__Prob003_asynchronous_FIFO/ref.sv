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

// Asynchronous FIFO reference (WIDTH=8, DEPTH=16 by default).
//  * binary pointers (one extra wrap bit) move on the clock edge of an accepted write / read;
//  * the Gray-coded copy of a pointer is registered on the NEXT edge of the same clock,
//    then passes two flip-flops of the other clock domain;
//  * wfull / rempty are computed combinationally from the own binary pointer and the synchronised
//    Gray pointer of the other domain: they assert right after the edge that writes the last free
//    entry / reads the last stored entry and deassert only after the synchronised pointer arrives;
//  * wrstn / rrstn are asynchronous active-low resets of their own domain.
module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
    input              wclk,
    input              rclk,
    input              wrstn,
    input              rrstn,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    function automatic [AW:0] ref_b2g(input [AW:0] b);
        ref_b2g = b ^ (b >> 1);
    endfunction

    reg [AW:0] wbin, rbin;          // binary pointers
    reg [AW:0] wgray_r, rgray_r;    // registered Gray copies (one edge after the binary pointer moved)
    reg [AW:0] rg_s1, rg_s2;        // read pointer synchronised into the write domain
    reg [AW:0] wg_s1, wg_s2;        // write pointer synchronised into the read domain

    assign wfull  = (ref_b2g(wbin) == {~rg_s2[AW:AW-1], rg_s2[AW-2:0]});
    assign rempty = (ref_b2g(rbin) == wg_s2);

    wire do_w = winc & ~wfull;
    wire do_r = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_r <= 0; rg_s1 <= 0; rg_s2 <= 0;
        end else begin
            if (do_w) wbin <= wbin + 1'b1;
            wgray_r <= ref_b2g(wbin);
            rg_s1   <= rgray_r;
            rg_s2   <= rg_s1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_r <= 0; wg_s1 <= 0; wg_s2 <= 0;
        end else begin
            if (do_r) rbin <= rbin + 1'b1;
            rgray_r <= ref_b2g(rbin);
            wg_s1   <= wgray_r;
            wg_s2   <= wg_s1;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram_i (
        .wclk(wclk), .wenc(do_w), .waddr(wbin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(do_r), .raddr(rbin[AW-1:0]), .rdata(rdata));
endmodule
