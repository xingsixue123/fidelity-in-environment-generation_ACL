module RefModule(input clk,rst_n,output reg [3:0] gray_out);
    reg phase;
    reg [3:0] binary_value;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin gray_out<=0;phase<=0;end
        else begin
            phase<=~phase;
            if(phase)begin
                binary_value={gray_out[3],gray_out[3]^gray_out[2],gray_out[3]^gray_out[2]^gray_out[1],gray_out[3]^gray_out[2]^gray_out[1]^gray_out[0]}+1'b1;
                gray_out<=binary_value^(binary_value>>1);
            end
        end
    end
endmodule
