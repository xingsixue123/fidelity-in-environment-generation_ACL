module RefModule(input clk,rst_n,input [7:0] a,b,c,output logic [7:0] d);
    logic [7:0] minimum_pipe;
    wire [7:0] ab_min=(a<b)?a:b;
    wire [7:0] minimum=(ab_min<c)?ab_min:c;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin minimum_pipe<=0;d<=0;end
        else begin minimum_pipe<=minimum;d<=minimum_pipe;end
    end
endmodule
