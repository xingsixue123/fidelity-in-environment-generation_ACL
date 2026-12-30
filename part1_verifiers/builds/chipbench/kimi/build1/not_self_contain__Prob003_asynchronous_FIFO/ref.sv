module RefModule #(parameter WIDTH=8,DEPTH=16)(input logic wclk,rclk,wrstn,rrstn,winc,rinc,
    input logic [WIDTH-1:0] wdata,output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam AW=$clog2(DEPTH);logic [WIDTH-1:0] mem[0:DEPTH-1];
    logic [AW:0] wb,wg,rb,rg,wq1,wq2,rq1,rq2;logic [AW:0] wbn,rbn;
    always_ff @(posedge wclk or negedge wrstn)begin
        if(!wrstn)begin wb<=0;wg<=0;wfull<=0;rq1<=0;rq2<=0;end else begin
            rq1<=rg;rq2<=rq1;wbn=wb+(winc&&!wfull);wg<=(wbn>>1)^wbn;wb<=wbn;
            wfull<=((wbn>>1)^wbn)=={~rq2[AW:AW-1],rq2[AW-2:0]};
            if(winc&&!wfull)mem[wb[AW-1:0]]<=wdata;
        end
    end
    always_ff @(posedge rclk or negedge rrstn)begin
        if(!rrstn)begin rb<=0;rg<=0;rempty<=1;wq1<=0;wq2<=0;rdata<=0;end else begin
            wq1<=wg;wq2<=wq1;rbn=rb+(rinc&&!rempty);rg<=(rbn>>1)^rbn;rb<=rbn;
            rempty<=((rbn>>1)^rbn)==wq2;if(rinc&&!rempty)rdata<=mem[rb[AW-1:0]];
        end
    end
endmodule
