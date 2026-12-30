module RefModule #(parameter WIDTH=8,DEPTH=16)(input wclk,rclk,wrstn,rrstn,winc,rinc,
    input [WIDTH-1:0] wdata,output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam AW=$clog2(DEPTH);
    logic [WIDTH-1:0] mem[0:DEPTH-1];
    logic [AW:0] wbin,wgray,rbin,rgray,wq1_rgray,wq2_rgray,rq1_wgray,rq2_wgray;
    wire [AW:0] wbin_next=wbin+((winc&&!wfull)?1:0);
    wire [AW:0] rbin_next=rbin+((rinc&&!rempty)?1:0);
    wire [AW:0] wgray_next=(wbin_next>>1)^wbin_next;
    wire [AW:0] rgray_next=(rbin_next>>1)^rbin_next;
    always @(posedge wclk or negedge wrstn)begin
        if(!wrstn)begin wbin<=0;wgray<=0;wq1_rgray<=0;wq2_rgray<=0;wfull<=0;end
        else begin
            wq1_rgray<=rgray;wq2_rgray<=wq1_rgray;wbin<=wbin_next;wgray<=wgray_next;
            wfull<=(wgray_next=={~wq2_rgray[AW:AW-1],wq2_rgray[AW-2:0]});
            if(winc&&!wfull)mem[wbin[AW-1:0]]<=wdata;
        end
    end
    always @(posedge rclk or negedge rrstn)begin
        if(!rrstn)begin rbin<=0;rgray<=0;rq1_wgray<=0;rq2_wgray<=0;rempty<=1;rdata<=0;end
        else begin
            rq1_wgray<=wgray;rq2_wgray<=rq1_wgray;rbin<=rbin_next;rgray<=rgray_next;
            rempty<=(rgray_next==rq2_wgray);
            if(rinc&&!rempty)rdata<=mem[rbin[AW-1:0]];
        end
    end
endmodule
