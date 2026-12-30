module RefModule #(parameter WIDTH=8,DEPTH=16)(input clk,rst_n,winc,rinc,
    input [WIDTH-1:0] wdata,output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam AW=$clog2(DEPTH);
    logic [WIDTH-1:0] mem[0:DEPTH-1];logic [AW:0] wptr,rptr;
    wire do_write=winc&&!wfull;wire do_read=rinc&&!rempty;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin wptr<=0;rptr<=0;wfull<=0;rempty<=1;rdata<=0;end
        else begin
            if(do_write)begin mem[wptr[AW-1:0]]<=wdata;wptr<=wptr+1;end
            if(do_read)begin rdata<=mem[rptr[AW-1:0]];rptr<=rptr+1;end
            case({do_write,do_read})
                2'b10:begin wfull<=((wptr+1-rptr)==DEPTH);rempty<=0;end
                2'b01:begin rempty<=((rptr+1)==wptr);wfull<=0;end
                default:begin end
            endcase
        end
    end
endmodule
