module RefModule(input clk,rst_n,data,output logic match,not_match);
    logic [2:0] count; logic [5:0] bits; logic finished,was_match;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin count<=0;bits<=0;finished<=0;was_match<=0;end
        else if(count==5)begin
            count<=0;bits<=0;finished<=1;was_match<=({bits[4:0],data}==6'b011100);
        end else begin count<=count+1;bits<={bits[4:0],data};finished<=0;end
    end
    always_comb begin match=rst_n&&finished&&was_match;not_match=rst_n&&finished&&!was_match;end
endmodule
