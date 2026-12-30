module RefModule #(parameter WIDTH=8,DEPTH=16)(input logic wclk,rclk,wrstn,rrstn,winc,rinc,input logic [WIDTH-1:0] wdata,output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam AW=$clog2(DEPTH);logic [WIDTH-1:0] memory[0:DEPTH-1];
    logic [AW:0] wbin,rbin,wgray,rgray;logic [AW:0] rq1_wgray,rq2_wgray,wq1_rgray,wq2_rgray;
    wire write_accept=winc&&!wfull;wire read_accept=rinc&&!rempty;
    wire [AW:0] wbin_next=wbin+write_accept;wire [AW:0] rbin_next=rbin+read_accept;
    wire [AW:0] wgray_next=(wbin_next>>1)^wbin_next;wire [AW:0] rgray_next=(rbin_next>>1)^rbin_next;
    wire [AW:0] full_compare=wq2_rgray^{2'b11,{(AW-1){1'b0}}};
    always_ff @(posedge wclk or negedge wrstn)begin
        if(!wrstn)begin wbin<=0;wgray<=0;wfull<=0;wq1_rgray<=0;wq2_rgray<=0;end
        else begin
            wq1_rgray<=rgray;wq2_rgray<=wq1_rgray;wbin<=wbin_next;wgray<=wgray_next;wfull<=(wgray_next==full_compare);
            if(write_accept)memory[wbin[AW-1:0]]<=wdata;
        end
    end
    always_ff @(posedge rclk or negedge rrstn)begin
        if(!rrstn)begin rbin<=0;rgray<=0;rempty<=1;rdata<=0;rq1_wgray<=0;rq2_wgray<=0;end
        else begin
            rq1_wgray<=wgray;rq2_wgray<=rq1_wgray;rbin<=rbin_next;rgray<=rgray_next;rempty<=(rgray_next==rq2_wgray);
            if(read_accept)rdata<=memory[rbin[AW-1:0]];
        end
    end
endmodule
