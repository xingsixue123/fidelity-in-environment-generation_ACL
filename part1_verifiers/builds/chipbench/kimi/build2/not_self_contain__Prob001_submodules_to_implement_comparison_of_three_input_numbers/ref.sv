module RefModule(input logic clk,rst_n,input logic [7:0] a,b,c,output logic [7:0] d);
    logic [7:0] minimum_ab,minimum_stage;
    always_comb minimum_ab=(a<b)?a:b;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin minimum_stage<=0;d<=0;end
        else begin minimum_stage<=(minimum_ab<c)?minimum_ab:c;d<=minimum_stage;end
    end
endmodule
