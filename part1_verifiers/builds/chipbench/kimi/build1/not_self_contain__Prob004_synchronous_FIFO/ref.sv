module RefModule #(parameter WIDTH=8,DEPTH=16)(input logic clk,rst_n,winc,rinc,input logic [WIDTH-1:0] wdata,
    output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam AW=$clog2(DEPTH);logic [WIDTH-1:0] mem[0:DEPTH-1];logic [AW:0] wp,rp;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin wp<=0;rp<=0;wfull<=0;rempty<=1;rdata<=0;end else begin
            if(winc&&!wfull)begin mem[wp[AW-1:0]]<=wdata;wp<=wp+1'b1;end
            if(rinc&&!rempty)begin rdata<=mem[rp[AW-1:0]];rp<=rp+1'b1;end
            case({winc&&!wfull,rinc&&!rempty})
                2'b10:begin wfull<=((wp+1'b1)-rp)==DEPTH;rempty<=0;end
                2'b01:begin rempty<=((rp+1'b1)==wp);wfull<=0;end
                2'b11:begin wfull<=wfull;rempty<=rempty;end
                default:begin wfull<=wfull;rempty<=rempty;end
            endcase
        end
    end
endmodule
