module RefModule(input logic clk,rst_n,output logic [3:0] gray_out);
    logic phase;logic [3:0] binary_value;
    always_comb begin binary_value[3]=gray_out[3];binary_value[2]=binary_value[3]^gray_out[2];binary_value[1]=binary_value[2]^gray_out[1];binary_value[0]=binary_value[1]^gray_out[0];end
    wire [3:0] incremented=binary_value+1'b1;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin gray_out<=0;phase<=0;end
        else begin phase<=~phase;if(phase)gray_out<=incremented^(incremented>>1);end
    end
endmodule
