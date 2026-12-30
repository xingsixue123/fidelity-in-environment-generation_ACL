module RefModule(
    input clk, rst_n, set, input [3:0] set_num,
    output logic zero, output logic [3:0] number
);
    logic [3:0] cnt, out;
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) cnt<=0;
        else if(set) cnt<=set_num;
        else cnt <= (cnt==15)?0:cnt+1;
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin out<=0; zero<=0; end
        else begin out<=cnt; zero<=(cnt==0); end
    end
    assign number=out;
endmodule
