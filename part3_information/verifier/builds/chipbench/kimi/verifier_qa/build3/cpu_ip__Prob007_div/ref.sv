module RefModule(input clk,rst,signed_div_i,input[31:0]opdata1_i,opdata2_i,
    input start_i,annul_i,output reg[63:0]result_o,output reg ready_o);
    localparam IDLE=0,DIVIDE=1,DIVZERO=2,READY=3;
    reg[1:0]state;
    reg[5:0]cycle_count;
    reg[31:0]quotient_magnitude,remainder_magnitude;
    reg[31:0]dividend_magnitude,divisor_magnitude;
    reg[31:0]signed_quotient,signed_remainder;
    always @(posedge clk)begin
        if(rst)begin state<=IDLE;cycle_count<=0;result_o<=0;ready_o<=0;quotient_magnitude<=0;remainder_magnitude<=0;end
        else case(state)
            IDLE:begin
                ready_o<=0;result_o<=0;
                if(start_i)begin
                    cycle_count<=0;
                    dividend_magnitude=(signed_div_i&&opdata1_i[31])?(~opdata1_i+1'b1):opdata1_i;
                    divisor_magnitude=(signed_div_i&&opdata2_i[31])?(~opdata2_i+1'b1):opdata2_i;
                    if(opdata2_i==0)state<=DIVZERO;
                    else begin
                        quotient_magnitude<=dividend_magnitude/divisor_magnitude;
                        remainder_magnitude<=dividend_magnitude%divisor_magnitude;
                        state<=DIVIDE;
                    end
                end
            end
            DIVIDE:begin
                if(annul_i)begin state<=IDLE;ready_o<=0;result_o<=0;end
                else if(cycle_count==33)begin
                    if(start_i)begin
                        signed_quotient=(signed_div_i&&(opdata1_i[31]^opdata2_i[31]))?(~quotient_magnitude+1'b1):quotient_magnitude;
                        signed_remainder=(signed_div_i&&opdata1_i[31])?(~remainder_magnitude+1'b1):remainder_magnitude;
                        result_o<={signed_remainder,signed_quotient};ready_o<=1;state<=READY;
                    end else begin state<=IDLE;ready_o<=0;result_o<=0;end
                end else cycle_count<=cycle_count+1;
            end
            DIVZERO:begin
                if(cycle_count==1)begin
                    if(start_i)begin result_o<=0;ready_o<=1;state<=READY;end
                    else begin state<=IDLE;ready_o<=0;result_o<=0;end
                end else cycle_count<=cycle_count+1;
            end
            default:begin
                if(!start_i)begin state<=IDLE;ready_o<=0;result_o<=0;end
            end
        endcase
    end
endmodule
