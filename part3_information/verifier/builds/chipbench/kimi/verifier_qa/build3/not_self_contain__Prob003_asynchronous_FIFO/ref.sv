module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(
    input wclk,wenc,input[$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,
    input rclk,renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
    reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];
    always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
    always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module RefModule #(parameter WIDTH=8,DEPTH=16)(
    input wclk,rclk,wrstn,rrstn,winc,rinc,input[WIDTH-1:0]wdata,
    output wfull,rempty,output[WIDTH-1:0]rdata);
    localparam AW=$clog2(DEPTH);
    reg[AW:0]wbin,rbin,wgray,rgray;
    reg[AW:0]wq1_rgray,wq2_rgray,rq1_wgray,rq2_wgray;
    wire[AW:0]sync_rbin,sync_wbin;
    wire write_accept=winc&&!wfull;
    wire read_accept=rinc&&!rempty;
    function[AW:0]bin_to_gray(input[AW:0]value);bin_to_gray=(value>>1)^value;endfunction
    function[AW:0]gray_to_bin(input[AW:0]value);
        integer bit_index;
        begin gray_to_bin[AW]=value[AW];for(bit_index=AW-1;bit_index>=0;bit_index=bit_index-1)gray_to_bin[bit_index]=gray_to_bin[bit_index+1]^value[bit_index];end
    endfunction
    assign sync_rbin=gray_to_bin(wq2_rgray);
    assign sync_wbin=gray_to_bin(rq2_wgray);
    assign wfull=wrstn&&((wbin-sync_rbin)==DEPTH);
    assign rempty=!rrstn||(rbin==sync_wbin);
    always @(posedge wclk or negedge wrstn)begin
        if(!wrstn)begin wbin<=0;wgray<=0;wq1_rgray<=0;wq2_rgray<=0;end
        else begin
            if(write_accept)wbin<=wbin+1;
            wgray<=bin_to_gray(wbin);
            wq1_rgray<=rgray;wq2_rgray<=wq1_rgray;
        end
    end
    always @(posedge rclk or negedge rrstn)begin
        if(!rrstn)begin rbin<=0;rgray<=0;rq1_wgray<=0;rq2_wgray<=0;end
        else begin
            if(read_accept)rbin<=rbin+1;
            rgray<=bin_to_gray(rbin);
            rq1_wgray<=wgray;rq2_wgray<=rq1_wgray;
        end
    end
    dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(
        .wclk(wclk),.wenc(write_accept),.waddr(wbin[AW-1:0]),.wdata(wdata),
        .rclk(rclk),.renc(read_accept),.raddr(rbin[AW-1:0]),.rdata(rdata));
endmodule
