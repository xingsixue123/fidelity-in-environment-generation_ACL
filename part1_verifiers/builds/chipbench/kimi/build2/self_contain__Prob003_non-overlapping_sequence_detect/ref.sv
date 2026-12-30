module RefModule(input logic clk,rst_n,data,output logic match,not_match);
    logic [2:0] position;logic bad;logic [1:0] result;
    localparam NONE=0,GOOD=1,BAD=2;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin position<=0;bad<=0;result<=NONE;end
        else if(position==5)begin position<=0;bad<=0;result<=(!bad&&data==1'b0)?GOOD:BAD;end
        else begin
            position<=position+1'b1;result<=NONE;
            case(position)0:if(data!=0)bad<=1;1:if(data!=1)bad<=1;2:if(data!=1)bad<=1;3:if(data!=1)bad<=1;4:if(data!=0)bad<=1;default:;endcase
        end
    end
    always_comb begin match=0;not_match=0;if(rst_n)begin match=(result==GOOD);not_match=(result==BAD);end end
endmodule
