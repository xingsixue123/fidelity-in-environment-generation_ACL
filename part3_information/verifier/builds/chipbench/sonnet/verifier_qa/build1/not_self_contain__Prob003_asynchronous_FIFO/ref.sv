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

// Asynchronous FIFO.
//  * binary pointers (one extra wrap bit) move on the edge that accepts a write / read
//  * the Gray-coded copy of a pointer is registered one edge of the same clock later
//  * the Gray copy then crosses into the other clock domain through two flip-flops
//  * wfull = (Gray(write pointer) == "inverted two MSBs" of the synchronised read pointer)
//    rempty = (Gray(read pointer) == synchronised write pointer)  -> flags are computed directly from the
//    synchronised value and from the local binary pointer, so assertion is right after the edge that fills /
//    empties the FIFO and de-assertion waits for the pointer to arrive through the synchroniser
//  * asynchronous active-low resets, each for its own clock domain (wrstn: write pointer, Gray copy and the
//    read-pointer synchroniser; rrstn: read pointer, Gray copy and the write-pointer synchroniser)
module RefModule #(parameter WIDTH = 8,
                   parameter DEPTH = 16)(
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

    reg [AW:0] wbin, rbin;               // binary pointers
    reg [AW:0] wgray_q, rgray_q;         // registered Gray copies (one edge after the pointer moved)
    reg [AW:0] rgray_s1, rgray_s2;       // read pointer synchronised into the wclk domain
    reg [AW:0] wgray_s1, wgray_s2;       // write pointer synchronised into the rclk domain

    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rgray_s2[AW:AW-1], rgray_s2[AW-2:0]});
    assign rempty = (rgray == wgray_s2);

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin     <= {(AW+1){1'b0}};
            wgray_q  <= {(AW+1){1'b0}};
            rgray_s1 <= {(AW+1){1'b0}};
            rgray_s2 <= {(AW+1){1'b0}};
        end else begin
            if (wen) wbin <= wbin + 1'b1;
            wgray_q  <= wgray;
            rgray_s1 <= rgray_q;
            rgray_s2 <= rgray_s1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin     <= {(AW+1){1'b0}};
            rgray_q  <= {(AW+1){1'b0}};
            wgray_s1 <= {(AW+1){1'b0}};
            wgray_s2 <= {(AW+1){1'b0}};
        end else begin
            if (ren) rbin <= rbin + 1'b1;
            rgray_q  <= rgray;
            wgray_s1 <= wgray_q;
            wgray_s2 <= wgray_s1;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk (wclk),
        .wenc (wen),
        .waddr(wbin[AW-1:0]),
        .wdata(wdata),
        .rclk (rclk),
        .renc (ren),
        .raddr(rbin[AW-1:0]),
        .rdata(rdata)
    );
endmodule
