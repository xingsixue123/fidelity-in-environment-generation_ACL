module RefModule(input clk,rst_n,input [1:0] wave_choice,output reg [4:0] wave);
    reg [3:0] square_count;
    reg triangle_up;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin wave<=0;square_count<=0;triangle_up<=0;end
        else begin
            case(wave_choice)
                0:begin
                    if(square_count==9)begin square_count<=0;wave<=(wave>=10)?0:20;end
                    else square_count<=square_count+1;
                end
                1:wave<=(wave>=20)?0:wave+1;
                default:begin
                    if(triangle_up)begin
                        if(wave>=20)begin wave<=19;triangle_up<=0;end else wave<=wave+1;
                    end else begin
                        if(wave==0)begin wave<=1;triangle_up<=1;end
                        else if(wave==1)begin wave<=0;triangle_up<=1;end
                        else wave<=wave-1;
                    end
                end
            endcase
        end
    end
endmodule
