module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(input wclk,wenc,
    input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,
    input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if(wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if(renc) rdata <= RAM_MEM[raddr];
endmodule

module RefModule #(parameter WIDTH=8, DEPTH=16)(input clk,rst_n,winc,rinc,
    input [WIDTH-1:0] wdata,output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam PTRW=$clog2(DEPTH), EXT=PTRW+1;
    logic [EXT-1:0] wptr,rptr;
    logic [PTRW-1:0] waddr,raddr;
    logic wen,ren;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) {wptr,rptr} <= 0;
        else begin
            if (wen) wptr <= wptr+1;
            if (ren) rptr <= rptr+1;
        end
    end
    assign wen = winc && !wfull;
    assign ren = rinc && !rempty;
    assign waddr = wptr[PTRW-1:0];
    assign raddr = rptr[PTRW-1:0];
    assign wfull = (wptr[EXT-1:PTRW] != rptr[EXT-1:PTRW]) && (wptr[PTRW-1:0] == rptr[PTRW-1:0]);
    assign rempty = (wptr == rptr);
    dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(.wclk(clk),.wenc(wen),.waddr,.wdata,.rclk(clk),.renc(ren),.raddr,.rdata);
endmodule
