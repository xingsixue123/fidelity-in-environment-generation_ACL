module RefModule(input clk,rst_n,output reg [3:0] Q);
    always @(posedge clk or negedge rst_n)begin if(!rst_n)Q<=0;else Q<={~Q[0],Q[3:1]};end
endmodule
