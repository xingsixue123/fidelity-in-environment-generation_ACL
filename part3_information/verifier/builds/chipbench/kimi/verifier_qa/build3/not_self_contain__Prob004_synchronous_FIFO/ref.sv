module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(
    input wclk,wenc,input[$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,
    input rclk,renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
    reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];
    always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
    always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module RefModule #(parameter WIDTH=8,DEPTH=16)(
    input clk,rst_n,winc,rinc,input[WIDTH-1:0]wdata,
    output wfull,rempty,output[WIDTH-1:0]rdata);
    localparam AW=$clog2(DEPTH);
    reg[AW:0]write_pointer,read_pointer;
    wire write_accept=winc&&!wfull;
    wire read_accept=rinc&&!rempty;
    assign wfull=rst_n&&((write_pointer-read_pointer)==DEPTH);
    assign rempty=!rst_n||(write_pointer==read_pointer);
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin write_pointer<=0;read_pointer<=0;end
        else begin if(write_accept)write_pointer<=write_pointer+1;if(read_accept)read_pointer<=read_pointer+1;end
    end
    dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(
        .wclk(clk),.wenc(write_accept),.waddr(write_pointer[AW-1:0]),.wdata(wdata),
        .rclk(clk),.renc(read_accept),.raddr(read_pointer[AW-1:0]),.rdata(rdata));
endmodule
