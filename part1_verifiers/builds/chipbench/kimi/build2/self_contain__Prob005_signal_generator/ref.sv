module RefModule(input logic clk,rst_n,input logic [1:0] wave_choice,output logic [4:0] wave);
    logic [3:0] square_count;logic triangle_down;logic [1:0] previous_choice;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin wave<=0;square_count<=0;triangle_down<=0;previous_choice<=0;end
        else begin
            previous_choice<=wave_choice;
            case(wave_choice)
                0:begin
                    if(previous_choice!=0)begin square_count<=0;if(wave!=20)wave<=0;end
                    else if(square_count==9)begin square_count<=0;wave<=(wave==20)?0:20;end
                    else square_count<=square_count+1'b1;
                end
                1:wave<=(wave>=20)?0:wave+1'b1;
                2:begin
                    if(previous_choice!=2)begin
                        if(wave==0)begin triangle_down<=0;wave<=1;end
                        else begin triangle_down<=1;wave<=wave-1'b1;end
                    end else if(triangle_down)begin
                        if(wave<=1)begin wave<=0;triangle_down<=0;end else wave<=wave-1'b1;
                    end else begin
                        if(wave>=20)begin wave<=20;triangle_down<=1;end else if(wave==19)begin wave<=20;triangle_down<=1;end else wave<=wave+1'b1;
                    end
                end
                default:wave<=wave;
            endcase
        end
    end
endmodule
