module RefModule(input clk,rst_n,data,output reg match,not_match);
    reg [2:0] position;
    reg prefix_good,terminal_match,terminal_valid;
    wire [5:0] pattern=6'b011100;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin position<=0;prefix_good<=1;terminal_match<=0;terminal_valid<=0;end
        else begin
            terminal_valid<=0;
            if(terminal_valid)begin
                position<=1;prefix_good<=(data==pattern[5]);
            end else if(position==5)begin
                terminal_valid<=1;terminal_match<=prefix_good&&(data==pattern[0]);position<=0;
            end else begin
                prefix_good<=prefix_good&&(data==pattern[5-position]);position<=position+1;
            end
        end
    end
    always @* begin
        match=rst_n&&terminal_valid&&terminal_match;
        not_match=rst_n&&terminal_valid&&!terminal_match;
    end
endmodule
