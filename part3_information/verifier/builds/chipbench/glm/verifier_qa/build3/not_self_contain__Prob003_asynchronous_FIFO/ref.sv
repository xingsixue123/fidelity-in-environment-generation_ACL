module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,
    input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,
    input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if(wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if(renc) rdata <= RAM_MEM[raddr];
endmodule

module RefModule #(parameter WIDTH=8, DEPTH=16)(input wclk,rclk,wrstn,rrstn,
    winc,rinc,input [WIDTH-1:0] wdata,output wfull,rempty,output [WIDTH-1:0] rdata);
    localparam PTRW=$clog2(DEPTH), EXT=PTRW+1;
    logic [EXT-1:0] wbin,wgray,wgray_next,rbin,rgray,rgray_next;
    logic [EXT-1:0] wgray_sync1,wgray_sync2,rgray_sync1,rgray_sync2;
    logic [PTRW-1:0] waddr,raddr;
    logic wen,ren;

    always_ff @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin wbin <= 0; wgray <= 0; wgray_next <= 0; end
        else begin
            if (wen) begin
                wbin <= wbin + 1;
                wgray_next <= (wbin+1) ^ ((wbin+1)>>1);
            end
            wgray <= wgray_next;
        end
    end
    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin rbin <= 0; rgray <= 0; rgray_next <= 0; end
        else begin
            if (ren) begin
                rbin <= rbin + 1;
                rgray_next <= (rbin+1) ^ ((rbin+1)>>1);
            end
            rgray <= rgray_next;
        end
    end
    always_ff @(posedge wclk or negedge wrstn) begin
        if (!wrstn) {rgray_sync1,rgray_sync2} <= 0;
        else begin rgray_sync1 <= rgray; rgray_sync2 <= rgray_sync1; end
    end
    always_ff @(posedge rclk or negedge rrstn) begin
        if (!rrstn) {wgray_sync1,wgray_sync2} <= 0;
        else begin wgray_sync1 <= wgray; wgray_sync2 <= wgray_sync1; end
    end
    assign wen = winc && !wfull;
    assign ren = rinc && (rgray != wgray_sync2);
    assign wfull = (wgray_sync2 == ((~rgray_sync2[EXT-1:PTRW] ^ {1'b0,rgray_sync2[PTRW-2:0]}) + 1));
    assign rempty = (rgray == wgray_sync2);
    assign waddr = wbin[PTRW-1:0];
    assign raddr = rbin[PTRW-1:0];
    dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(.wclk,.wenc(wen),.waddr,.wdata,.rclk,.renc(ren),.raddr,.rdata);
endmodule
