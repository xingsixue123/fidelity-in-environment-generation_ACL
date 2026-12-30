module RefModule(input logic clk,rst_n,input logic [1:0] wave_choice,output logic [4:0] wave);
    logic [3:0] count;logic triangle_up;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin wave<=0;count<=0;triangle_up<=0;end else case(wave_choice)
            0:begin triangle_up<=0;if(count==9)begin count<=0;wave<=(wave==0)?20:0;end else count<=count+1'b1;end
            1:begin triangle_up<=0;count<=0;wave<=(wave>=20)?0:wave+1'b1;end
            2:begin
                count<=0;if(wave==0)begin wave<=1;triangle_up<=1;end else if(wave>=20)begin wave<=19;triangle_up<=0;end
                else if(triangle_up)wave<=wave+1'b1;else wave<=wave-1'b1;
            end
            default:begin count<=0;triangle_up<=0;end
        endcase
    end
endmodule
