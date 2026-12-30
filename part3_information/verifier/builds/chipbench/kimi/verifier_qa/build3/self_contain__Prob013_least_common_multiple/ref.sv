module RefModule #(parameter DATA_W=8)(
    input clk,rst_n,
    input [DATA_W-1:0] A,B,
    input vld_in,
    output reg [2*DATA_W-1:0] lcm_out,
    output reg [DATA_W-1:0] mcd_out,
    output reg vld_out
);
    localparam IDLE=0,REDUCE=1,FINISH=3;
    reg [1:0] state;
    reg [DATA_W-1:0] work_a,work_b,orig_a,orig_b;
    reg [2*DATA_W-1:0] product;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin state<=IDLE;lcm_out<=0;mcd_out<=0;vld_out<=0;work_a<=0;work_b<=0;orig_a<=0;orig_b<=0;product<=0;end
        else begin
            vld_out<=0;
            case(state)
                IDLE:if(vld_in)begin work_a<=A;work_b<=B;orig_a<=A;orig_b<=B;product<=A*B;state<=REDUCE;end
                REDUCE:begin
                    if(work_a==work_b)state<=FINISH;
                    else if(work_a>work_b)work_a<=work_a-work_b;
                    else work_b<=work_b-work_a;
                end
                default:begin mcd_out<=work_a;lcm_out<=product/work_a;vld_out<=1;state<=IDLE;end
            endcase
        end
    end
endmodule
