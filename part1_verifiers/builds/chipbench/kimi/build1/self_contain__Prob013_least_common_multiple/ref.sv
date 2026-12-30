module RefModule(input logic clk,rst_n,input logic [7:0] A,B,input logic vld_in,output logic [15:0] lcm_out,output logic [7:0] mcd_out,output logic vld_out);
    logic [1:0] state;logic [7:0] x,y,original_a,original_b;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin state<=0;x<=0;y<=0;original_a<=0;original_b<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end else begin
            vld_out<=0;case(state)
                0:if(vld_in)begin x<=A;y<=B;original_a<=A;original_b<=B;state<=1;end
                1:begin
                    if(x==0||y==0)begin x<=(x==0)?y:x;state<=2;end
                    else if(x==y)state<=2;else if(x>y)x<=x-y;else y<=y-x;
                end
                default:begin mcd_out<=x;lcm_out<=(x==0)?0:(original_a/x)*original_b;vld_out<=1;state<=0;end
            endcase
        end
    end
endmodule
