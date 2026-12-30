module RefModule(input logic clk,rst_n,a,output logic match);
    logic [8:0] bits;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin bits<=0;match<=0;end
        else begin match<=(bits[8:6]==3'b011)&&(bits[2:0]==3'b110);bits<={bits[7:0],a};end
    end
endmodule
