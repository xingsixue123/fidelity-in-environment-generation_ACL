module RefModule(input clk,rst_n,input [1:0] wave_choice,output logic [4:0] wave);
    logic [3:0] square_phase;logic triangle_down;logic [1:0] previous_choice;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin wave<=0;square_phase<=0;triangle_down<=1;previous_choice<=0;end
        else begin
            previous_choice<=wave_choice;
            case(wave_choice)
                0:begin
                    if(previous_choice!=0)square_phase<=0;
                    else if(square_phase==10)begin square_phase<=0;wave<=(wave==0)?20:0;end
                    else square_phase<=square_phase+1;
                end
                1:wave<=(wave>=20)?0:wave+1;
                2:begin
                    if(previous_choice!=2)triangle_down<=(wave!=0);
                    if(wave==0)begin wave<=1;triangle_down<=0;end
                    else if(wave==20)begin wave<=19;triangle_down<=1;end
                    else if((previous_choice!=2)?1:triangle_down)wave<=wave-1;
                    else wave<=wave+1;
                end
                default:wave<=wave;
            endcase
        end
    end
endmodule
